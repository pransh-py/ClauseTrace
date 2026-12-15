"""Lifecycle tests exercise HTTP boundaries without starting a database or loading weights."""

import time
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from fastapi.testclient import TestClient

from clausetrace import local_review as api
from tests.test_sessions import FakeLedger, NoModelEngine, web

HEAD = {"X-ClauseTrace": "1"}
URL = "/api/agreements"


@pytest.fixture
def local(monkeypatch):
    monkeypatch.setenv("CT_AGREEMENTS", "1")
    monkeypatch.setattr(web, "DealLedger", FakeLedger)
    monkeypatch.setattr(web, "Engine", NoModelEngine)
    monkeypatch.setattr(api.volatile, "recover", lambda: None)
    with TestClient(web.app, base_url="http://127.0.0.1:8080", client=("127.0.0.1", 14000)) as client:
        yield client


def begin(local):
    r = local.post(URL, headers=HEAD, json={})
    assert r.status_code == 200
    assert r.headers["cache-control"] == "no-store"
    return {**HEAD, "x-workspace": r.json()["key"]}


def test_requires_explicit_loopback(local, monkeypatch):
    assert local.post(URL, json={}).status_code == 403
    for header in (
        {"origin": "https://other.example"},
        {"host": "other.example"},
        {"x-forwarded-for": "127.0.0.1"},
        {"cf-connecting-ip": "10.0.0.1"},
    ):
        assert local.post(URL, json={}, headers={**HEAD, **header}).status_code == 404
    monkeypatch.delenv("CT_AGREEMENTS")
    assert local.post(URL, json={}, headers=HEAD).status_code == 404
    assert local.get("/agreements").status_code == 404


@pytest.mark.parametrize("cause", ["idle", "absolute", "deleted"])
def test_expiry_and_separation(local, cause):
    a, b = begin(local), begin(local)
    r = web.app.state.local_pool.reviews[a["x-workspace"]]
    before = r.touched
    assert local.get(URL, headers=a).status_code == 200 and before == r.touched
    assert local.get(URL).status_code == 401
    if cause == "deleted":
        assert local.delete(URL, headers=a).json() == {"ended": True, "cleanup": True}
    elif cause == "idle":
        r.touched = time.monotonic() - 901
    else:
        r.created = time.monotonic() - 7201
    assert local.get(URL, headers=a).status_code == 401
    assert local.post(URL, headers=a, json={"question": "Is it over?"}).status_code == 401
    assert local.get(URL, headers=b).status_code == 200


def test_invalid_payload_never_leaks(local):
    a = begin(local)
    for kwargs in (dict(content="secret-marker"), dict(json={"unknown": "secret-marker"})):
        response = local.post(URL, headers=a, **kwargs)
        assert response.status_code in (415, 422)
        assert "secret-marker" not in response.text
    assert local.post(URL, headers=a, json={"question": "before upload"}).status_code == 409


def test_close_during_setup(local, monkeypatch):
    started, release = Event(), Event()
    cleaned = []

    def allocate(name):
        started.set()
        release.wait(8)
        return ("local", "temporary")

    monkeypatch.setattr(api.volatile, "allocate", allocate)
    monkeypatch.setattr(api.volatile, "destroy", cleaned.append)
    a = begin(local)
    with ThreadPoolExecutor(2) as pool:
        upload = pool.submit(local.post, URL, headers=a, json={"documents": []})
        assert started.wait(4)
        close = pool.submit(local.delete, URL, headers=a)
        try:
            for _ in range(60):
                if local.get(URL, headers=a).status_code == 401:
                    break
            assert a["x-workspace"] not in web.app.state.local_pool.reviews
        finally:
            release.set()
        assert close.result().json()["cleanup"] and len(cleaned) == 1
        assert upload.result().status_code == 401


@pytest.mark.asyncio
async def test_disposal_retried_without_reopening():
    p = api.Pool()
    r = api.Review()
    p.reviews[r.key] = r
    calls = []

    async def stop():
        calls.append(1)
        if len(calls) == 1:
            raise OSError()

    r.terminate = stop
    assert not await p.close(r)
    assert not r.remaining() and r in p.pending and not p.reviews
    await p.stop()
    assert not p.pending and len(calls) == 2


def test_cannot_replace_queued_items_with_another_bundle(local, monkeypatch):
    a = begin(local)
    r = web.app.state.local_pool.reviews[a["x-workspace"]]
    r.busy = True
    assert local.post(URL, headers=a, json={"documents": []}).status_code == 409
    assert local.get(URL, headers=a).status_code == 200
