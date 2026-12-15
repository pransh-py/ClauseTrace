"""Loopback-only review API. The public gateway has no routes to these endpoints."""

from __future__ import annotations

import asyncio
import json
import os
import secrets
import sys
import time
from contextlib import suppress
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

from . import volatile

router = APIRouter()
LIMIT = 24 * 1024 * 1024
API = "/api/agreements"
NULL = "This review has ended. Open the files again."


def enabled(request):
    return (
        os.getenv("CT_AGREEMENTS") == "1"
        and request.client
        and request.client.host in ("127.0.0.1", "::1")
        and request.url.hostname in ("127.0.0.1", "localhost", "::1")
        and request.url.scheme == "http"
        and request.headers.get("origin", f"http://{request.url.netloc}")
        == f"http://{request.url.netloc}"
        and not any(k in request.headers for k in ("forwarded", "x-forwarded-for", "cf-connecting-ip"))
    )


class Review:
    def __init__(self):
        self.name = volatile.handle()
        self.key = secrets.token_urlsafe(32)
        self.created = self.touched = time.monotonic()
        self.process = None
        self.busy = False
        self.closed = False
        self.setup = None
        self.closing = None

    def remaining(self):
        now = time.monotonic()
        return max(0, int(min(self.created + 7200, self.touched + 900) - now)) if not self.closed else 0

    def require(self):
        if not self.remaining():
            raise HTTPException(401, NULL)

    async def start(self):
        self.connection = await asyncio.to_thread(volatile.allocate, self.name)
        self.require()
        self.process = await asyncio.create_subprocess_exec(
            sys.executable,
            "-B",
            "-m",
            "clausetrace.contract_worker",
            self.name,
            env={
                **os.environ,
                "HF_HUB_OFFLINE": "1",
                "TRANSFORMERS_OFFLINE": "1",
                "TOKENIZERS_PARALLELISM": "false",
            },
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            limit=12 * 1024 * 1024,
        )

    async def exchange(self, payload):
        self.require()
        create = "documents" in payload
        if self.busy or create == (self.setup is not None):
            raise HTTPException(409, "Open a new review or wait for the current request.")
        self.busy = True
        self.touched = time.monotonic()
        try:
            async with asyncio.timeout(120):
                if create:
                    self.setup = asyncio.create_task(self.start())
                    await asyncio.shield(self.setup)
                    self.require()
                    payload["connection"] = self.connection
                p = self.process
                p.stdin.write(json.dumps(payload).encode() + b"\n")
                await p.stdin.drain()
                line = await p.stdout.readline()
                self.require()
                data = json.loads(line)
                if "invalid" in data:
                    raise HTTPException(422, data["invalid"])
                if "failure" in data:
                    raise RuntimeError("Review failed")
                return data
        finally:
            self.busy = False

    async def terminate(self):
        if self.setup:
            with suppress(Exception):
                await asyncio.shield(self.setup)
            if self.process:
                p = self.process
                if p.returncode is None:
                    with suppress(ProcessLookupError):
                        p.kill()
                # exchange() owns the only read on stdout, even during revocation.
                # Responses are bounded below the StreamReader limit.
                await p.wait()
            await asyncio.to_thread(volatile.destroy, self.name)


class Pool:
    def __init__(self):
        self.reviews = {}
        self.pending = set()

    async def close(self, r):
        r.closed = True
        self.reviews.pop(r.key, None)
        self.pending.add(r)
        if not r.closing or r.closing.done():
            r.closing = asyncio.create_task(r.terminate())
        try:
            await asyncio.shield(r.closing)
        except Exception:
            return False
        self.pending.discard(r)
        return True

    async def reap(self):
        while True:
            for r in [*self.reviews.values(), *self.pending]:
                if not r.remaining() or (r.process and r.process.returncode is not None):
                    await self.close(r)
            await asyncio.sleep(10)

    async def stop(self):
        await asyncio.gather(*(self.close(r) for r in [*self.reviews.values(), *self.pending]))


async def body(request, limit):
    if request.headers.get("content-type", "").split(";")[0] != "application/json":
        raise HTTPException(415, "Supply JSON with base64 file contents.")
    buf = bytearray()
    async for chunk in request.stream():
        if len(buf) + len(chunk) > limit:
            raise HTTPException(413, "Reduce the total file size.")
        buf.extend(chunk)
    try:
        value = json.loads(buf)
    except (ValueError, RecursionError):
        raise HTTPException(422, "Invalid request.") from None
    if len(buf) > 8192 and request.headers.get("x-workspace") and isinstance(value, dict) and not ({"documents", "extend"} & value.keys()):
        raise HTTPException(413, "Reduce the request size.")
    if not isinstance(value, dict):
        raise HTTPException(422, "Invalid request.")
    return value


@router.get("/agreements")
async def agreements(request: Request):
    if not enabled(request):
        raise HTTPException(404, "Local agreement review is disabled.")
    return FileResponse(Path(__file__).with_name("workspace") / "agreements.html")


@router.api_route(API, methods=["POST", "GET", "DELETE"])
async def workspace(request: Request):
    if not enabled(request):
        raise HTTPException(404, "Local agreement review is disabled.")
    pool = request.app.state.local_pool
    key = request.headers.get("x-workspace")
    r = pool.reviews.get(key)
    if request.method != "POST" or key is not None:
        if not r:
            raise HTTPException(401, NULL)
        if request.method == "DELETE":
            done = await pool.close(r)
            return JSONResponse({"ended": True, "cleanup": done}, status_code=200 if done else 202)
        r.require()
        if request.method == "GET":
            return {"seconds": r.remaining()}
    payload = await body(request, LIMIT)
    if "extend" in payload and (set(payload) != {"extend"} or not r or not r.setup):
        raise HTTPException(422, "Append files to an existing review.")
    opening = "documents" in payload
    if set(payload) - ({"documents", "as_of"} if opening else {"dates", "as_of", "question", "mode", "extend", "exclude", "track", "forget"}):
        raise HTTPException(422, "Invalid review fields.")
    if r is None:
        if payload and not opening:
            raise HTTPException(401, NULL)
        if len(pool.reviews) + len(pool.pending) >= 4:
            raise HTTPException(429, "End another local review before starting a new one.")
        r = Review()
        pool.reviews[r.key] = r
        if not payload:
            return {"key": r.key, "seconds": r.remaining()}
    try:
        result = await r.exchange(payload)
        r.require()
        return {**result, "key": r.key, "seconds": r.remaining()}
    except HTTPException as exc:
        if exc.status_code != 409 and (opening or exc.status_code == 401):
            await pool.close(r)
        raise
    except BaseException as exc:
        await pool.close(r)
        if isinstance(exc, asyncio.CancelledError):
            raise
        raise HTTPException(
            503, "Review unavailable. Check Docker, the local model files and document size."
        ) from None
