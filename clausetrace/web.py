"""Public practice desk and an opt-in loopback agreement workspace."""
from __future__ import annotations
import asyncio
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager, suppress
import secrets
import time
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.gzip import GZipMiddleware
from pydantic import BaseModel, ConfigDict, Field

from .config import HOME
from .engine import Engine
from .validation import validate_reading
from . import local_review, terms
from .handoff import counsel_note
from .exhibits import SOURCES, BY_KEY, DealLedger, combined
from .review import Session, RequestData, Evidence, edge, rehearse, alternatives

STATIC = Path(__file__).with_name("static")
WORKSPACE = Path(__file__).with_name("workspace")
COOKIE = "ct_session"


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid",str_strip_whitespace=True)
    version: int
    action: Literal["preview","apply","add","activity","claim","notice","flag","match","brief"]
    candidate: Literal["filing", "guadalupe"] | None = None
    corpus: Literal["calpine","commonpaper"] = "calpine"
    evidence: Evidence | None = None
    entry: RequestData | None = None
    claim: str | None = Field(default=None, min_length=4, max_length=400)
    event_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{1,32}$")
    event_date: str | None = Field(default=None, pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")


def dispose(sessions, sid):
    review = sessions.pop(sid, None)
    if review is not None:
        review.dispose()


def dispose_all(sessions):
    for sid in list(sessions):
        dispose(sessions, sid)


def purge(sessions):
    for sid, s in list(sessions.items()):
        if not s.remaining():
            dispose(sessions, sid)


async def reap(sessions):
    while True:
        await asyncio.sleep(30)
        purge(sessions)


class PublicClaims:
    """One worker owns the model and the event loop of its async graph connections."""

    def __init__(self):
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="public-claims")
        self.runner = asyncio.Runner()
        self.answerer = Engine(HOME/"public")
        self.standard = Engine(HOME/"standard")
        self.busy = False

    async def submit(self, claim, corpus):
        if self.busy:
            raise HTTPException(429, "Another claim is being checked. Try again in a few seconds.")
        future = asyncio.get_running_loop().run_in_executor(self.pool, self._run, claim, corpus)
        self.busy = True

        def settled(task):
            self.busy = False
            if not task.cancelled():
                task.exception()  # An HTTP disconnect can leave no waiter.

        future.add_done_callback(settled)
        # A disconnect must not free the slot while native inference is still running.
        return await asyncio.shield(future)

    def _run(self, claim, corpus):
        return self.runner.run(self._answer(claim, corpus))

    async def _answer(self, claim, corpus):
        engine = self.answerer
        if engine.answerer is None:
            await engine.setup()
        if corpus == "commonpaper":
            self.standard.answerer = engine.answerer
            self.standard.encoder = engine.encoder
            return await terms.check(self.standard, claim, *terms.read())
        doc, refs = combined(SOURCES)
        if engine.doc_id is None:
            await engine.index(doc)
        result = await engine.ask(doc["id"], claim, "graph")
        validate_reading(result, len(refs))
        return {"label":result["label"], "citations":[refs[i] for i in result["cited"]],
                "searched":[dict(source=refs[r["span"]][0], part=refs[r["span"]][1], via=r["via"])
                            for r in result["path"]], "tokens":result["source_tokens"]}

    def _shutdown(self):
        try:
            try:
                self.runner.run(self.standard.close())
            finally:
                self.runner.run(self.answerer.close())
        finally:
            self.runner.close()

    async def close(self):
        try:
            await asyncio.get_running_loop().run_in_executor(self.pool, self._shutdown)
        finally:
            self.pool.shutdown(wait=True)


@asynccontextmanager
async def lifespan(app):
    state = app.state
    state.sessions = {}
    state.ledger = DealLedger()
    state.claims = PublicClaims()
    state.next_ask = 0
    if os.getenv("CT_AGREEMENTS")=="1":
        await asyncio.to_thread(local_review.volatile.recover)
    state.local_pool = local_review.Pool()
    janitor = asyncio.create_task(state.local_pool.reap())
    worker = asyncio.create_task(reap(state.sessions))
    try:
        await state.ledger.load()
        yield
    finally:
        janitor.cancel()
        with suppress(asyncio.CancelledError):
            await janitor
        await state.local_pool.stop()
        worker.cancel()
        with suppress(asyncio.CancelledError):
            await worker
        dispose_all(state.sessions)
        try:
            await state.ledger.close()
        finally:
            await state.claims.close()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


app.include_router(local_review.router)

@app.get("/assets/desk.html")
def desk_alias():
    return FileResponse(WORKSPACE / "desk.html")


app.mount("/assets", GZipMiddleware(StaticFiles(directory=STATIC), minimum_size=1024, compresslevel=4),
          name="assets")
app.mount("/workspace", StaticFiles(directory=WORKSPACE), name="workspace")


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method not in ("GET","HEAD"):
        # Reject cross-site writes, missing non-simple headers and oversized bodies.
        if request.headers.get("x-clausetrace") != "1" or request.headers.get("sec-fetch-site","same-origin") not in ("same-origin","none"):
            return JSONResponse({"detail":"Invalid origin"},403)
        size = request.headers.get("content-length","0" if request.method == "DELETE" else "")
        limit = local_review.LIMIT if request.url.path==local_review.API and local_review.enabled(request) else 12288
        if not size.isdigit() or len(size)>10 or int(size)>limit or "transfer-encoding" in request.headers:
            return JSONResponse({"detail":"Request too large"},413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({"detail":"Check the fields, date range and request length."},422)


@app.get("/")
def home(request: Request):
    return FileResponse(WORKSPACE / "desk.html" if "view" in request.query_params else STATIC / "index.html")


async def evidence(current):
    try:
        async with asyncio.timeout(8):
            edges = await current.ledger.read()
            event = edge(edges,"fact:completion","OCCURRED_ON")
            roles = await current.ledger.affected_roles(event["dst"])
            if not roles:
                raise RuntimeError("Missing event dependency")
            return edges, roles
    except Exception as error:
        raise HTTPException(503,"The evidence graph is unavailable. Current decisions are withheld.") from error


def active(request):
    sessions = request.app.state.sessions
    sid = request.cookies.get(COOKIE)
    review = sessions.get(sid)
    if not review or not review.remaining():
        dispose(sessions, sid)
        raise HTTPException(401,"This session has ended.")
    if review.generation != request.headers.get("x-review-id"):
        raise HTTPException(401,"The workspace changed in another tab.")
    return review


def view(review, edges, roles, trial=None):
    base = review.base
    planned = trial if trial is not None else base
    preview = rehearse(review.rows, base, planned, edges, roles)
    scopes, comparisons = alternatives(review.rows,base,planned,edges,roles)
    return dict(generation=review.generation, version=review.version, seconds=int(review.remaining()),
                scopes=scopes, alternatives=comparisons,
                evidence=base.model_dump(mode="json"), trial=planned.model_dump(mode="json"),
                event_roles=sorted(roles), **preview, history=review.history,
                archived_paths=review.archived_paths, tasks=list(review.tasks.values()))


@app.post("/api/overview")
async def overview(request: Request):
    # Anonymous, read-only fixture. Never inspect or allocate the visitor's review.
    edges,roles = await evidence(request.app.state)
    fixture = Session()
    result = rehearse(fixture.rows, fixture.base, Evidence(closing=True), edges, roles)
    return {"rows": result["rows"], "sources": [s.record() for s in SOURCES], "local_review": bool(local_review.enabled(request))}


@app.post("/api/session")
async def start(request: Request):
    state = request.app.state
    edges,roles = await evidence(state)
    purge(state.sessions)
    sid = request.cookies.get(COOKIE)
    if sid not in state.sessions:
        if len(state.sessions)>=100:
            raise HTTPException(429,"Review capacity reached. Try again later.")
        sid = secrets.token_urlsafe(32)
        state.sessions[sid] = Session()
    review = state.sessions[sid]
    trial = Evidence(closing=True) if review.version == 1 else review.base
    data = view(review,edges,roles,trial)
    data["sources"] = [s.record() for s in BY_KEY.values()]
    data["sources_by_version"] = state.ledger.versions
    data["local_review"] = bool(local_review.enabled(request))
    response = JSONResponse(data)
    response.set_cookie(COOKIE,sid,httponly=True,samesite="strict",
                        secure=request.url.scheme=="https",path="/",max_age=7200)
    return response


@app.delete("/api/session")
async def end(request: Request):
    active(request)
    dispose(request.app.state.sessions, request.cookies.get(COOKIE))
    response = JSONResponse({"ended":True})
    response.delete_cookie(COOKIE)
    return response


@app.get("/api/status")
async def status(request: Request):
    review = active(request)
    return {"seconds":int(review.remaining()),"version":review.version}


async def check_claim(state, review, claim, corpus="calpine"):
    if state.claims.busy or time.monotonic()<max(state.next_ask,review.last_ask+3):
        raise HTTPException(429,"Another claim is being checked. Try again in a few seconds.")
    review.last_ask = time.monotonic()
    state.next_ask = review.last_ask+1.5
    try:
        return await state.claims.submit(claim, corpus)
    except HTTPException:
        raise
    except Exception as err:
        raise HTTPException(503,"Claim check unavailable. No alternative answer was substituted.") from err


@app.post("/api/change")
async def change(request: Request, change: Change):
    state = request.app.state
    review = active(request)
    version = change.version
    if version != review.version:
        raise HTTPException(409,"Another tab changed this review. Reload to continue.")
    if change.action == "activity":
        review.touched = time.monotonic()
        return {"seconds":int(review.remaining())}
    edges,roles = await evidence(state)
    if active(request) is not review or version != review.version:
        raise HTTPException(409,"The review changed during lookup. Refresh the page.")
    try:
        # Authorization and request scope must both pass before any session mutation.
        if change.evidence is not None:
            change.evidence.validate_scope(review.rows)
        review.touched = time.monotonic()
        if change.action == "brief" and change.evidence is not None:
            return {"brief":counsel_note(review, change.evidence, edges, roles),
                    "seconds":int(review.remaining())}
        if change.action == "match" and change.candidate:
            event = next(e for e in edges if e["source"] == change.candidate and e["rel"] == "OCCURRED_ON")
            condition = edge(edges, "gate:closing", "DEFINED_BY", event["src"])
            return dict(linked=bool(condition), roles=sorted(roles) if condition else [],
                        source=event["source"], event=event["dst"].split(":")[1],
                        seconds=int(review.remaining()))
        if change.action == "flag" and change.event_id and change.event_date:
            from datetime import date
            date.fromisoformat(change.event_date)
            existing = review.tasks.get(change.event_id)
            if not existing or existing["date"] == change.event_date:
                raise HTTPException(409, "Choose an existing event and a different proposed date.")
            if existing.get("proposed_date",change.event_date) != change.event_date:
                raise HTTPException(409, "This event already has a different correction pending.")
            if "proposed_date" not in existing:
                existing.update(proposed_date=change.event_date,status="Date disputed")
                review.version += 1
            return view(review,edges,roles,change.evidence)
        if change.action == "claim" and change.claim:
            try:
                result = await check_claim(state,review,change.claim,change.corpus)
            except HTTPException:
                active(request)
                raise
            if active(request) is not review or version!=review.version:
                raise HTTPException(409,"This session changed. Discarding the result.")
            return {"result":result, "seconds":int(review.remaining())}
        if change.action == "notice" and change.event_id and change.event_date:
            from datetime import date
            date.fromisoformat(change.event_date)
            trigger = edge(edges,"event:disclosure","NOTICE_AFTER")
            if not trigger:
                raise HTTPException(503,"Notice rule unavailable")
            days = int(trigger["dst"].split(":")[1])
            task = dict(id=change.event_id, date=change.event_date, days=days,
                        source=trigger["source"], status="Verify business calendar")
            if change.event_id in review.tasks:
                if review.tasks[change.event_id]!=task:
                    raise HTTPException(409,"This event already has a different recorded date.")
            elif len(review.tasks)<12:
                review.tasks[change.event_id] = task
                review.version += 1
            else:
                raise ValueError("Session task limit reached")
            return view(review,edges,roles,change.evidence)
        if change.action == "add" and change.entry:
            identifier = review.add(change.entry)
            return {**view(review,edges,roles), "added":identifier}
        if change.action in {"preview","apply"} and change.evidence is not None:
            data = view(review,edges,roles,change.evidence)
            if change.action=="apply":
                review.revise(change.evidence,data)
                return view(review,edges,roles)
            return data
    except ValueError as err:
        raise HTTPException(422, str(err)) from err
    raise HTTPException(422,"Missing fields for this action")
