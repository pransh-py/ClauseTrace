"""Public-only review lifecycle and evidence contract."""
from copy import deepcopy
from threading import Event
from concurrent.futures import ThreadPoolExecutor

import pytest

from tests.test_sessions import (client, start, web, session_for, change, NoModelEngine)


@pytest.mark.parametrize("exit_mode", ["delete", "idle", "absolute", "janitor", "shutdown"])
def test_dispose_while_other_code_still_holds_session(client, exit_mode):
    _, headers = start(client)
    s = session_for(client)
    assert change(client, headers, 1, "apply", evidence={"consent":["A01"], "purpose":["A03"],
                                                         "closing":True}).status_code == 200
    assert change(client, headers, 2, "notice", event_id="demo", event_date="2017-02-09").status_code == 200
    held = [s.rows, s.history, s.tasks, s.base.consent, s.base.purpose]
    assert all(held)
    if exit_mode == "delete":
        assert client.delete("/api/session", headers=headers).status_code == 200
    elif exit_mode == "shutdown":
        web.dispose_all(web.app.state.sessions)
    else:
        if exit_mode == "absolute":
            s.created -= 7201
        else:
            s.touched -= 901
        if exit_mode == "janitor":
            web.purge(web.app.state.sessions)
    assert client.get("/api/status",headers=headers).status_code == 401
    assert not any(held) and not s.base.closing and not s.remaining()


def sample():
    return dict(label="Entailment", cited=[0], retrieved=[0,1], source_tokens=11,
                path=[{"span":i,"via":"rrf","rank":1} for i in range(2)],
                attempts=[dict(retrieval_ms=4, inference_ms=70)])


@pytest.mark.parametrize("bad", [
    {"label":"INVALID"}, {"label":"NotMentioned"}, {"retrieved":[0,0]},
    {"cited":[False]}, {"cited":[-1]}, {"cited":[2]}, {"cited":[]}, {"cited":[0,1]},
    {"source_tokens":801}, {"source_tokens":True}, {"path":[]},
    {"attempts":[dict(retrieval_ms=0,inference_ms=float("nan"))]},
    {"path":[{"span":1,"via":"rrf"},{"span":0,"via":"rrf"}]}, {"error":"provider failed"},
])
@pytest.mark.parametrize("corpus", ["calpine","commonpaper"])
def test_reject_malformed_before_returning_any_arm(client,monkeypatch,bad,corpus):
    async def setup(engine):
        engine.answerer=engine.encoder=object()

    async def index(engine, doc):
        engine.doc_id=doc["id"]

    async def ask(engine,did,q,arm):
        return {**sample(), **deepcopy(bad if arm=="graph" else {})}

    monkeypatch.setattr(NoModelEngine,"setup",setup)
    monkeypatch.setattr(NoModelEngine,"index",index,raising=False)
    monkeypatch.setattr(NoModelEngine,"ask",ask,raising=False)
    monkeypatch.setattr(web.terms,"read",lambda:web.terms.segment("1. **Demo**. Test. Again.",expected=1))
    _,headers=start(client)
    r = change(client,headers,1,"claim",corpus=corpus,claim="Public synthetic claim.")
    assert r.status_code==503 and "result" not in r.json()
    assert "Public synthetic" not in r.text and "INVALID" not in r.text
    assert session_for(client).version == 1


def test_pending_native_claim_is_rejected_after_session_is_disposed(client,monkeypatch):
    _,headers=start(client)
    s = session_for(client)
    entered, release = Event(), Event()
    async def threaded(state,review,claim,corpus):
        import asyncio
        entered.set()
        assert await asyncio.to_thread(release.wait,4)
        return sample()
    monkeypatch.setattr(web,"check_claim",threaded)
    with ThreadPoolExecutor(max_workers=1) as pool:
        r=pool.submit(change,client,headers,1,"claim",claim="Synthetic claim.")
        try:
            assert entered.wait(2)
            assert client.delete("/api/session",headers=headers).status_code==200
            assert not r.done() and not s.rows
        finally:
            release.set()
        assert r.result(timeout=3).status_code==401
