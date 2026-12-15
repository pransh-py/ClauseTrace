"""Counsel handoff uses session data and freshly validated exhibit links."""
from copy import deepcopy

from clausetrace.exhibits import BY_KEY
from tests.test_sessions import client, start, session_for, web, change


def note(client, headers, version=1, **evidence):
    response = change(client, headers, version, "brief", evidence=evidence)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert set(response.json()) == {"brief", "seconds"}
    return response.json()["brief"]


def test_note_is_read_only_and_distinguishes_history(client):
    state, headers = start(client)
    review = session_for(client)
    def facts():
        return review.rows, review.history, review.archived_paths, review.tasks, review.base, review.version
    initial = deepcopy(facts())
    report = note(client, headers, closing=True, purpose=["A03"], consent=["H05"])
    assert facts() == initial
    assert report["active"] == report["ready"] == 4
    assert report["preview"] is True and report["version"] == 1
    assert report["compared_to"] == 1
    assert report["newly_ready"] == ["A01", "A02", "A03"]
    by_id = {row["id"]:row for row in report["requests"]}
    assert set(by_id) == set(review.rows)
    prior = by_id["H05"]
    assert prior["group"] == "history" and prior["label"] == "Review prior share"
    assert prior["route"] == "Prior written consent" and "late" in prior["missing"]
    assert by_id["A04"]["change"] == "unchanged"
    assert by_id["A03"]["change"] == "newly_ready"
    assert "purpose" in by_id["A03"]["assumptions"]
    assert report["trial"] == {"closing":True, "purpose":["A03"], "consent":["H05"]}
    assert report["saved"] == state["evidence"]


def test_every_reference_maps_to_exact_excerpt_once(client):
    _, headers = start(client)
    report = note(client, headers, closing=True)
    citations = report["citations"]
    assert len({(item["key"],item["part"]) for item in citations}) == len(citations)
    assert {item["key"] for item in citations} == {"nda","sale","amendment","filing"}
    for item in citations:
        src = BY_KEY[item["key"]]
        a,b = item["range"]
        assert src.text[a:b] == item["text"] == src.fragments[item["part"]]
        assert item["digest"] == src.record()["digest"]
        assert item["version"] == "synthetic-" + src.key
        assert item["url"] == src.url
    requests = {r["id"]:r for r in report["requests"]}
    def path(key):
        return [citations[s["ref"] - 1]["key"] for s in requests[key]["steps"]]
    assert path("A03") == ["amendment","sale","filing","nda"]
    assert path("A04") == ["amendment","nda"]
    assert requests["A03"]["group"] == "missing"


def test_same_status_new_basis_and_withdrawal_survive_saving(client):
    _, headers = start(client)
    assert change(client, headers, 1, "apply", evidence={"closing":True}).status_code == 200
    report = note(client, headers, 2, consent=["A01"])
    a, b = report["requests"][:2]
    assert a["label"] == a["previous_label"] == "Ready for counsel"
    assert a["route"] != a["previous_route"] and a["change"] == "basis"
    assert b["change"] == "lost" and b["group"] == "missing"
    assert report["lost"] == ["A02"]
    assert any(c["key"] == "filing" for c in report["citations"])
    assert a["previous_refs"] != [s["ref"] for s in a["steps"]]
    assert change(client, headers, 2, "apply", evidence=report["trial"]).status_code == 200
    saved = note(client, headers, 3, **report["trial"])
    assert not saved["preview"] and saved["compared_to"] == 2
    assert saved["requests"] == report["requests"]
    assert saved["citations"] == report["citations"]
    assert saved["saved"] == report["saved"]
    assert saved["lost"] == report["lost"]


def test_do_not_project_last_change_over_unrelated_new_requests(client):
    _, headers = start(client)
    assert change(client, headers, 1, "apply", evidence={"closing":True}).status_code == 200
    assert change(client, headers, 2, "add", entry=dict(recipient="Demo", file="Memo",
                 role="lender", date_on="2014-07-03")).status_code == 200
    report = note(client, headers, 3, closing=True)
    assert report["compared_to"] is None and report["newly_ready"] == []
    assert all(r["change"] == "unchanged" for r in report["requests"])
    assert report["requests"][-1]["id"] == "A06"


def test_reject_unknown_stale_forged_revoked_or_unavailable(client):
    _, headers = start(client)
    assert change(client, headers, 1, "brief", evidence={"purpose":["A99"]}).status_code == 422
    assert change(client, headers, 1, "brief", evidence={}, label="approved").status_code == 422
    assert change(client, headers, 1, "brief").status_code == 422
    assert change(client, headers, 1, "apply", evidence={"closing":True}).status_code == 200
    assert change(client, headers, 1, "brief", evidence={}).status_code == 409
    web.app.state.ledger.failed = True
    assert change(client, headers, 2, "brief", evidence={}).status_code == 503
    web.app.state.ledger.failed = False
    web.app.state.ledger.on_read = lambda: session_for(client).dispose()
    assert change(client, headers, 2, "brief", evidence={}).status_code == 401

def test_consent_is_distinct_from_unmet_criteria_and_old_refs(client):
    _, headers = start(client)
    for i,role in enumerate(("purchaser","other")):
        assert change(client,headers,i+1,"add",entry=dict(recipient="Sample", file="Excerpt",
            role=role,date_on="2014-07-02")).status_code == 200
    trial = dict(closing=True,consent=["A06","A07"])
    report = note(client,headers,3,**trial)
    for row in report["requests"][-2:]:
        assert [s["title"] for s in row["steps"]] == ["Prior written consent"]
        assert report["citations"][row["steps"][0]["ref"]-1]["part"] == 0
        assert row["group"] == "ready"
        assert row["alternative_steps"][0]["title"] in {"Recipient category","Unverified category"}
    assert any(step["state"]=="alert" for step in report["requests"][-2]["alternative_steps"])
    assert change(client,headers,3,"apply",evidence=trial).status_code == 200
    removed = note(client,headers,4)
    for row in removed["requests"][-2:]:
        assert row["change"] == "lost" and not row["alternative_steps"]
        assert len(row["previous_refs"]) == 1
        cite = removed["citations"][row["previous_refs"][0]-1]
        assert cite["key"] == "nda" and cite["part"] == 0
