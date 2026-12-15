"""Isolated HTTP adversarial checks; fake ledger never contacts a service."""
from copy import deepcopy
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from clausetrace.exhibits import BY_KEY, DealExtractor
import clausetrace.web as web


class FakeLedger:
    def __init__(self):
        self.versions = {key: "synthetic-" + key for key in BY_KEY}
        self.edges = []
        self.failed = False
        self.on_read = None

    async def load(self):
        for source in BY_KEY.values():
            result = await DealExtractor().extract(SimpleNamespace(text=source.text))
            self.edges.extend({"src": r.from_entity, "rel": r.type, "dst": r.to_entity,
                               **r.properties, "version": self.versions[source.key]} for r in result.relations)

    async def read(self):
        if self.failed:
            raise RuntimeError("synthetic unavailable graph")
        if self.on_read:
            self.on_read()
        return deepcopy(self.edges)

    async def affected_roles(self, proof):
        frontier = {proof}
        for relationship in ("OCCURRED_ON", "DEFINED_BY", "REQUIRES"):
            frontier = {e["src"] for e in self.edges if e["rel"] == relationship and e["dst"] in frontier}
        return {value.split(":", 1)[1] for value in frontier if value.startswith("role:")}

    async def close(self):
        pass


class NoModelEngine:
    def __init__(self, workspace):
        self.answerer = None
        self.doc_id = None

    async def setup(self):
        raise AssertionError("These tests must not invoke a model")

    async def close(self):
        pass


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(web, "DealLedger", FakeLedger)
    monkeypatch.setattr(web, "Engine", NoModelEngine)
    with TestClient(web.app) as isolated:
        yield isolated


WRITE = {"x-clausetrace": "1", "sec-fetch-site": "same-origin"}


def start(client):
    response = client.post("/api/session", headers=WRITE, json={})
    assert response.status_code == 200
    body = response.json()
    return body, {**WRITE, "x-review-id": body["generation"]}


def session_for(client):
    return web.app.state.sessions[client.cookies.get(web.COOKIE)]


def change(client, headers, version, action, **kwargs):
    return client.post("/api/change", headers=headers,
                       json={"version": version, "action": action, **kwargs})


def test_preview_does_not_persist_and_apply_is_versioned(client):
    initial, headers = start(client)
    session = session_for(client)
    frozen = deepcopy((session.rows, session.base, session.history, session.tasks, session.version))
    preview = change(client, headers, 1, "preview", evidence={"closing": True})
    assert preview.status_code == 200
    assert preview.json()["newly_ready"] == ["A01", "A02"]
    assert (session.rows, session.base, session.history, session.tasks, session.version) == frozen
    applied = change(client, headers, 1, "apply", evidence={"closing": True})
    assert applied.status_code == 200
    assert applied.json()["version"] == 2
    assert len(applied.json()["history"]) == 1
    stale = change(client, headers, 1, "apply", evidence={"closing": False})
    assert stale.status_code == 409
    assert session.base.closing is True
    repeat = change(client, headers, 2, "apply", evidence={"closing": True})
    assert repeat.json()["version"] == 2


def test_foreign_generation_and_foreign_request_cannot_cross_sessions(client):
    first, first_headers = start(client)
    first_cookie = client.cookies.get(web.COOKIE)
    added = change(client, first_headers, 1, "add", entry={"recipient": "Private synthetic recipient",
        "file": "Private synthetic file", "role": "other", "date_on": "2014-07-03"})
    assert added.status_code == 200
    client.cookies.clear()
    second, second_headers = start(client)
    second_cookie = client.cookies.get(web.COOKIE)
    assert second_cookie != first_cookie
    assert second["generation"] != first["generation"]
    assert all(row["id"] != "A06" for row in second["rows"])
    assert client.get("/api/status", headers=first_headers).status_code == 401
    foreign = change(client, second_headers, 1, "preview", evidence={"consent": ["A06"]})
    assert foreign.status_code == 422
    assert session_for(client).version == 1
    assert session_for(client).tasks == {}


def test_end_revokes_session_and_replacement_changes_generation(client):
    first, headers = start(client)
    assert client.delete("/api/session", headers={**headers, "content-length": "0"}).status_code == 200
    assert client.get("/api/status", headers=headers).status_code == 401
    second, _ = start(client)
    assert second["generation"] != first["generation"]
    assert client.get("/api/status", headers=headers).status_code == 401


def test_bodyless_delete_accepts_valid_authenticated_session(client):
    _, headers = start(client)
    # HTTP permits a DELETE with no body and no Content-Length header.
    assert client.delete("/api/session", headers=headers).status_code == 200


def test_expiry_rejects_actions_and_new_session_starts_empty(client):
    first, headers = start(client)
    session = session_for(client)
    session.tasks["synthetic"] = {"id": "synthetic"}
    session.touched -= 901
    response = change(client, headers, 1, "activity")
    assert response.status_code == 401
    assert not web.app.state.sessions
    replacement, _ = start(client)
    assert replacement["generation"] != first["generation"]
    assert replacement["version"] == 1
    assert replacement["tasks"] == []


def test_expiry_during_evidence_lookup_cannot_apply(client):
    _, headers = start(client)
    session = session_for(client)
    web.app.state.ledger.on_read = lambda: setattr(session, "touched", session.touched - 901)
    response = change(client, headers, 1, "apply", evidence={"closing": True})
    assert response.status_code == 401
    assert session.version == 1
    assert not session.base.closing


def test_version_change_during_lookup_cannot_overwrite_newer_review(client):
    _, headers = start(client)
    session = session_for(client)
    web.app.state.ledger.on_read = lambda: setattr(session, "version", 2)
    response = change(client, headers, 1, "apply", evidence={"closing": True})
    assert response.status_code == 409
    assert session.version == 2
    assert not session.base.closing


def test_graph_failure_withholds_decision_without_persisting(client):
    _, headers = start(client)
    session = session_for(client)
    web.app.state.ledger.failed = True
    response = change(client, headers, 1, "apply", evidence={"closing": True})
    assert response.status_code == 503
    assert "withheld" in response.json()["detail"]
    assert session.version == 1
    assert not session.base.closing


def test_notice_replay_and_conflicting_date_are_idempotent(client):
    _, headers = start(client)
    assert session_for(client).tasks == {}
    first = change(client, headers, 1, "notice", event_id="event-1", event_date="2017-03-01")
    assert first.status_code == 200
    assert first.json()["version"] == 2
    assert first.json()["tasks"] == [{"id": "event-1", "date": "2017-03-01", "days": 15,
                                      "source": "notice", "status": "Verify business calendar"}]
    replay = change(client, headers, 2, "notice", event_id="event-1", event_date="2017-03-01")
    assert replay.status_code == 200
    assert replay.json()["version"] == 2
    assert len(replay.json()["tasks"]) == 1
    conflict = change(client, headers, 2, "notice", event_id="event-1", event_date="2017-03-02")
    assert conflict.status_code == 409
    assert session_for(client).version == 2
    assert session_for(client).tasks["event-1"]["date"] == "2017-03-01"


def test_invalid_notice_payload_must_not_create_task_or_revision(client):
    _, headers = start(client)
    session = session_for(client)
    response = change(client, headers, 1, "notice", event_id="event-bad-scope", event_date="2017-03-01",
                      evidence={"consent": ["nonexistent-other-session-case"]})
    assert response.status_code == 422
    assert session.version == 1
    assert session.tasks == {}


def test_invalid_calendar_date_does_not_start_notice(client):
    _, headers = start(client)
    response = change(client, headers, 1, "notice", event_id="invalid-day", event_date="2017-02-30")
    assert response.status_code == 422
    assert session_for(client).tasks == {}
    assert session_for(client).version == 1


def test_notice_identifier_is_scoped_to_session(client):
    _, first_headers = start(client)
    first_cookie = client.cookies.get(web.COOKIE)
    first = change(client, first_headers, 1, "notice", event_id="same-event", event_date="2017-03-01")
    assert first.status_code == 200
    client.cookies.clear()
    _, second_headers = start(client)
    second = change(client, second_headers, 1, "notice", event_id="same-event", event_date="2017-03-02")
    assert second.status_code == 200
    assert second.json()["tasks"][0]["date"] == "2017-03-02"
    assert web.app.state.sessions[first_cookie].tasks["same-event"]["date"] == "2017-03-01"


def test_write_origin_guard_and_unknown_fields_reject_without_mutation(client):
    _, headers = start(client)
    cross_site = {**headers, "sec-fetch-site": "cross-site"}
    response = change(client, cross_site, 1, "apply", evidence={"closing": True})
    assert response.status_code == 403
    assert session_for(client).version == 1
    response = change(client, headers, 1, "apply", evidence={"closing": True, "grant_access": True})
    assert response.status_code == 422
    assert session_for(client).version == 1

def test_filing_identity_before_date_and_before_mutation(client):
    earlier, headers = start(client)
    unrelated = change(client, headers, 1, "match", candidate="guadalupe").json()
    assert not unrelated["linked"] and unrelated["roles"] == []
    assert unrelated["event"] == "2014-02-26"
    related = change(client, headers, 1, "match", candidate="filing").json()
    assert related["linked"] and related["roles"] == ["purchaser"]
    assert related["event"] == "2014-07-03"
    assert change(client, headers, 1, "match", candidate="other").status_code == 422
    again, _ = start(client)
    assert earlier["rows"] == again["rows"] and again["version"] == 1


def test_compare_all_subsets_including_negative_and_historical_cases(client):
    earlier, headers = start(client)
    assert [s["gain"] for s in earlier["alternatives"]] == [2, 1, 0, 2, 3, 1, 3]
    new = dict(recipient="Rae", file="Terms", role="purchaser",
               date_on="2014-07-02", purpose="evaluation")
    assert change(client, headers, 1, "add", entry=new).status_code == 200
    selected = dict(closing=True, consent=["A01","A02","H05"], purpose=["A03"])
    current = change(client, headers, 2, "preview", evidence=selected).json()
    assert current["alternatives"][0]["gain"] == 2
    assert current["alternatives"][1]["gain"] == 2
    assert current["alternatives"][-1]["newly_ready"] == ["A01","A02","A03"]
    assert session_for(client).version == 2
    saved = change(client, headers, 2, "apply", evidence=selected).json()
    assert not any(x["gain"] for x in saved["alternatives"])


def test_notice_correction_preserves_original_and_requires_review(client):
    _, headers = start(client)
    base = dict(event_id="case", event_date="2017-03-01")
    assert change(client, headers, 1, "notice", **base).status_code == 200
    amendment = dict(event_id="case", event_date="2017-03-02")
    response = change(client, headers, 2, "flag", **amendment).json()
    task, = response["tasks"]
    assert task["date"] == base["event_date"] and task["proposed_date"] == amendment["event_date"]
    assert task["status"] == "Date disputed" and response["version"] == 3
    repeat = change(client, headers, 3, "flag", **amendment).json()
    assert repeat["tasks"] == [task] and repeat["version"] == 3
    assert change(client, headers, 3, "flag", event_id="other", event_date="2017-03-03").status_code == 409

def test_unauthorized_corpus_and_url_cannot_invoke_a_model(client):
    _,headers=start(client)
    response=change(client,headers,1,"claim",corpus="external",claim="A public statement")
    assert response.status_code==422
    response=change(client,headers,1,"claim",corpus="calpine",claim="A public statement",url="https://example.com")
    assert response.status_code==422
    assert session_for(client).version==1


def test_model_unavailability_never_generates_fallback_label(client):
    _,headers=start(client)
    response=change(client,headers,1,"claim",corpus="commonpaper",claim="A public statement")
    assert response.status_code==503
    assert "result" not in response.json()
    assert "Claim check unavailable" in response.json()["detail"]
    assert session_for(client).version==1


def test_claim_result_discarded_when_session_ends_mid_answer(client,monkeypatch):
    _,headers=start(client)
    async def revoke(state,review,claim,corpus):
        state.sessions.clear()
        return {"label":"Entailment"}
    monkeypatch.setattr(web,"check_claim",revoke)
    response=change(client,headers,1,"claim",corpus="commonpaper",claim="A public statement")
    assert response.status_code==401
    assert "result" not in response.json()


def test_active_model_cannot_block_revocation_or_accept_second_job(client,monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    import threading

    _,headers=start(client)
    entered,release=threading.Event(),threading.Event()
    threads=[]

    async def setup(engine):
        threads.append(threading.get_ident())
        engine.answerer=engine.encoder=object()

    async def inference(engine,claim,doc,refs):
        threads.append(threading.get_ident())
        entered.set()
        if not release.wait(2):
            raise RuntimeError("Status or revocation blocked by inference")
        return {"label":"Entailment"}

    monkeypatch.setattr(NoModelEngine,"setup",setup)
    monkeypatch.setattr(web.terms,"read",lambda: (None,None))
    monkeypatch.setattr(web.terms,"check",inference)
    job=dict(corpus="commonpaper",claim="A public claim")
    with ThreadPoolExecutor(max_workers=1) as pool:
        first=pool.submit(change,client,headers,1,"claim",**job)
        try:
            assert entered.wait(1)
            assert client.get("/api/status",headers=headers).status_code==200
            assert not first.done()
            assert change(client,headers,1,"claim",**job).status_code==429
            assert client.delete("/api/session",headers=headers).status_code==200
            assert not first.done()
        finally:
            release.set()
        result=first.result(timeout=3)
        assert result.status_code==401 and "result" not in result.json()
    assert len(threads)==2 and threads[0]==threads[1]


@pytest.mark.asyncio
async def test_disconnect_keeps_model_slot_until_native_work_finishes(monkeypatch):
    import asyncio
    import threading
    entered,release=threading.Event(),threading.Event()
    batch=web.PublicClaims()

    async def simulate(claim,corpus):
        entered.set()
        release.wait(3)
        return {"label":"Entailment"}

    monkeypatch.setattr(batch,"_answer",simulate)
    try:
        task=asyncio.create_task(batch.submit("First","calpine"))
        assert await asyncio.to_thread(entered.wait,1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert batch.busy
        with pytest.raises(web.HTTPException) as busy:
            await batch.submit("Second","calpine")
        assert busy.value.status_code==429
        release.set()
        async with asyncio.timeout(2):
            while batch.busy:
                await asyncio.sleep(.01)
        assert (await batch.submit("Third","calpine"))["label"]=="Entailment"
    finally:
        release.set()
        await batch.close()

def test_public_overview_is_graph_backed_read_only_and_never_displays_an_active_workspace(client):
    fresh=client.post("/api/overview",headers=WRITE,json={})
    assert fresh.status_code==200 and not web.app.state.sessions
    assert "set-cookie" not in fresh.headers and len(fresh.json()["rows"])==5
    _,headers=start(client)
    added=change(client,headers,1,"add",entry={"recipient":"Private synthetic recipient",
        "file":"Private synthetic file","role":"other","date_on":"2014-07-03"})
    assert added.status_code==200
    actual=client.post("/api/overview",headers=WRITE,json={})
    assert actual.json()==fresh.json() and "Private synthetic" not in actual.text
    assert session_for(client).version==2
    web.app.state.ledger.failed=True
    assert client.post("/api/overview",headers=WRITE,json={}).status_code==503


def test_static_css_negotiates_compression_without_altering_content():
    client = TestClient(web.app)
    path = "/assets/site.css"
    plain = client.get(path, headers={"Accept-Encoding":"identity"})
    compressed = client.get(path, headers={"Accept-Encoding":"gzip"})
    assert plain.status_code == compressed.status_code == 200
    assert "content-encoding" not in plain.headers
    assert compressed.headers.get("content-encoding") == "gzip"
    assert "Accept-Encoding" in compressed.headers["vary"]
    assert compressed.content == plain.content
    assert client.get("/").headers.get("content-encoding") is None
