"""Exercise bounded fictional sessions, including saturation and recovery."""
import time
from unittest.mock import patch

from fastapi.testclient import TestClient

from tests.test_sessions import (client, start, session_for, change, FakeLedger, NoModelEngine,
                                 web, WRITE)
from clausetrace.review import Evidence, RequestData, rehearse


def test_session_saturation_and_recovery(client):
    for _ in range(100):
        client.cookies.clear()
        _,headers=start(client)
    last = client.cookies.get(web.COOKIE)
    client.cookies.clear()
    response=client.post("/api/session", headers=WRITE,json={})
    assert response.status_code == 429 and "set-cookie" not in response.headers
    assert len(web.app.state.sessions)==100
    client.cookies.set(web.COOKIE,last)
    assert client.get("/api/status",headers=headers).status_code==200
    assert client.delete("/api/session",headers=headers).status_code==200
    client.cookies.clear()
    new,new_headers=start(client)
    assert len(web.app.state.sessions)==100
    assert new_headers!=headers and new["version"]==1


def test_saturate_requests_notices_and_revisions(client):
    _,headers=start(client)
    s=session_for(client)
    for i in range(20):
        result=change(client, headers, s.version, "add", entry={"recipient":"Fictional",
          "file":"File "+str(i),"role":"purchaser","date_on":"2014-07-03"})
        assert result.status_code==(200 if i<19 else 422)
    for i in range(13):
        result=change(client, headers, s.version, "notice", event_id="synthetic"+str(i),
                      event_date="2017-02-09")
        assert result.status_code==(200 if i<12 else 422)
    assert (s.version, len(s.rows),len(s.tasks))==(32,24,12)
    fill_history(s,web.app.state.ledger.edges)
    failed=change(client,headers,s.version,"apply",evidence={"closing":True})
    assert failed.status_code==422
    assert (s.version,len(s.history),s.base.closing)==(92,60,False)
    assert change(client,headers,s.version,"preview",evidence={"closing":True}).status_code==200
    assert client.delete("/api/session",headers=headers).status_code==200
    assert not (s.tasks or s.history or s.rows)


def fill_history(s,edges):
    for i in range(60):
        proof=Evidence(closing=(i%2==0))
        s.revise(proof,rehearse(s.rows,s.base,proof,edges,{"purchaser"}))


def replay():
    with (patch.object(web,"DealLedger",FakeLedger),patch.object(web,"Engine",NoModelEngine),
          TestClient(web.app) as http):
        _,headers=start(http)
        s=session_for(http)
        while len(s.rows)<24:
            s.add(RequestData(recipient="Fictional", file="File "+str(len(s.rows)),
                               role="purchaser", date_on="2014-07-03"))
        fill_history(s,web.app.state.ledger.edges)
        before=time.perf_counter()
        result=change(http,headers,s.version,"preview",evidence={"closing": True})
        elapsed=(time.perf_counter()-before)*1000
        return result, elapsed


def test_preview_response_at_capacity():
    result,_=replay()
    assert result.status_code==200
    assert len(result.json()["history"])==60
    assert len(result.content)<512*1024


if __name__=="__main__":
    reply,ms=replay()
    print("POST /api/change   |   local synthetic review at capacity")
    print("24 requests, 60 revisions   |   preview closing filing")
    print(f"HTTP {reply.status_code}    {len(reply.json()['history'])} revisions in history")
    print(f"Response body      {len(reply.content):,} bytes")
    print(f"TestClient time    {ms:,.1f} ms   (single observation)")


def test_history_shared_paths_are_exact_and_disposed(client):
    _,headers=start(client)
    s=session_for(client)
    for state in (True, False, True):
        preview=change(client,headers,s.version,"preview",evidence={"closing":state}).json()
        applied=change(client,headers,s.version,"apply",evidence={"closing":state}).json()
        old=applied["history"][-1]
        assert [row["id"] for row in old["rows"]]==preview["changed"]
        for item in old["rows"]:
            live=next(r for r in preview["rows"] if r["id"]==item["id"])
            for key in ("before","after"):
                assert applied["archived_paths"][item[key]]==live[key]
    assert len(applied["archived_paths"])<=8
    assert applied["history"][0]["rows"]==applied["history"][2]["rows"]
    saved=s.archived_paths
    assert saved and client.delete("/api/session",headers=headers).status_code==200
    assert not saved
    client.cookies.clear()
    assert not start(client)[0]["archived_paths"]


def test_legacy_workspace_route_uses_current_history_reader(client):
    desk = client.get("/?view=desk")
    alias = client.get("/assets/desk.html")
    assert alias.status_code == 200 and desk.content == alias.content
    assert "/workspace/brief.js" in desk.text
