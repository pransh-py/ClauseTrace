"""Synthetic domain checks using actual public-exhibit extraction, with no database."""
import asyncio
from copy import deepcopy
from datetime import date
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from clausetrace.exhibits import BY_KEY, DealExtractor
from clausetrace.review import Evidence, RequestData, Session, decision, examples, rehearse
import clausetrace.review as review_module


@pytest.fixture
def edges():
    async def extract():
        found = []
        for source in BY_KEY.values():
            result = await DealExtractor().extract(SimpleNamespace(text=source.text))
            for relation in result.relations:
                found.append({"src": relation.from_entity, "rel": relation.type,
                              "dst": relation.to_entity, **relation.properties,
                              "version": "synthetic-" + source.key})
                for citation in relation.evidence:
                    assert source.text[citation.start_offset:citation.end_offset] == citation.quote
        return found
    return asyncio.run(extract())


def preview(rows, base, proposed, edges):
    return rehearse(rows, base, proposed, edges, {"purchaser"})


def by_id(result):
    return {row["id"]: row for row in result["rows"]}


def test_actual_extractor_keeps_lender_independent_of_closing(edges):
    requirements = {(e["src"], e["dst"]) for e in edges if e["rel"] == "REQUIRES"}
    assert ("role:purchaser", "gate:closing") in requirements
    assert ("role:lender", "gate:closing") not in requirements
    assert any(e["src"] == "event:disclosure" and e["dst"] == "businessdays:15" for e in edges)


def test_preview_is_pure_and_counts_requests_once(edges):
    session = Session()
    original = deepcopy((session.rows, session.base, session.history, session.tasks, session.version))
    result = preview(session.rows, session.base, Evidence(closing=True), edges)
    assert result["newly_ready"] == ["A01", "A02"]
    assert (session.rows, session.base, session.history, session.tasks, session.version) == original
    result_again = preview(session.rows, session.base, Evidence(closing=True), edges)
    assert result_again == result
    rows = by_id(result)
    assert rows["A03"]["after"]["missing"] == ["purpose"]
    assert rows["A04"]["before"] == rows["A04"]["after"]
    assert not rows["A04"]["revisited"]
    assert rows["H05"]["revisited"]
    assert not rows["H05"]["after"]["ready"]
    assert "late" in rows["H05"]["after"]["missing"]


def test_combinations_are_not_sum_of_independent_ready_counts(edges):
    rows, base = examples(), Evidence()
    purpose = preview(rows, base, Evidence(purpose={"A03"}), edges)
    closing = preview(rows, base, Evidence(closing=True), edges)
    both = preview(rows, base, Evidence(closing=True, purpose={"A03"}), edges)
    assert purpose["newly_ready"] == []
    assert closing["newly_ready"] == ["A01", "A02"]
    assert both["newly_ready"] == ["A01", "A02", "A03"]


def test_consent_is_exactly_scoped_and_history_stays_manual(edges):
    rows = examples()
    result = preview(rows, Evidence(), Evidence(consent={"A01", "H05"}), edges)
    assert result["newly_ready"] == ["A01"]
    by = by_id(result)
    assert not by["A02"]["after"]["ready"]
    assert by["A01"]["after"]["route"] == "Prior written consent"
    assert by["H05"]["after"]["warning"]
    assert not by["H05"]["after"]["ready"]
    with pytest.raises(ValueError, match="existing request"):
        preview(rows, Evidence(), Evidence(consent={"other-session-A06"}), edges)


def test_withdrawal_returns_only_dependent_requests_to_review(edges):
    result = preview(examples(), Evidence(closing=True), Evidence(), edges)
    assert result["lost"] == ["A01", "A02"]
    assert "A04" not in result["changed"]
    assert "A03" in result["changed"]


def test_event_date_and_purpose_are_independent_conditions(edges):
    for day, ready, missing in [("2014-07-02", False, "late"), ("2014-07-03", True, None)]:
        request = RequestData(recipient="Buyer", file="File", role="purchaser", purpose="evaluation", date_on=day)
        result = decision("A", request, Evidence(closing=True), edges)
        assert result["ready"] is ready
        assert (missing in result["missing"]) if missing else not result["missing"]
    request = RequestData(recipient="Buyer", file="File", role="purchaser", date_on="2014-07-03")
    assert decision("A", request, Evidence(closing=True), edges)["missing"] == ["purpose"]


def test_missing_completion_is_not_a_negative_event(edges):
    missing = [e for e in edges if e["rel"] != "OCCURRED_ON"]
    request = examples()["A01"]
    result = decision("A01", request, Evidence(closing=True), missing)
    assert not result["ready"]
    assert "closing" in result["missing"]
    assert "late" not in result["missing"]


def test_revisions_are_monotonic_no_op_safe_and_preserve_history(edges):
    session = Session()
    base = Evidence(closing=True)
    changes = preview(session.rows, session.base, base, edges)
    session.revise(base, changes)
    assert session.version == 2
    frozen_history = deepcopy(session.history)
    session.revise(Evidence(closing=True), changes)
    assert session.version == 2
    next_evidence = Evidence(closing=True, purpose={"A03"})
    session.revise(next_evidence, preview(session.rows, session.base, next_evidence, edges))
    assert session.version == 3
    assert session.history[:1] == frozen_history
    assert session.history[0]["before"]["closing"] is False
    assert session.history[0]["after"]["closing"] is True
    with pytest.raises(ValueError):
        session.require(session.generation, 2)


def test_add_increments_version_and_unknown_fields_or_dates_are_rejected():
    session = Session()
    key = session.add(RequestData(recipient="New", file="New", role="other", date_on="2014-07-03"))
    assert key == "A06"
    assert session.version == 2
    with pytest.raises(ValidationError):
        RequestData(recipient="New", file="New", role="other", date_on="2014-04-16")
    with pytest.raises(ValidationError):
        RequestData(recipient="New", file="New", role="other", date_on="2014-07-03", approved=True)


def test_idle_and_absolute_expiry_cannot_be_extended_past_cap(monkeypatch):
    clock = SimpleNamespace(now=1000.0)
    monkeypatch.setattr(review_module, "time", SimpleNamespace(monotonic=lambda: clock.now))
    session = Session(created=1000, touched=1000)
    assert session.remaining() == 900
    clock.now = 1899
    assert session.remaining() == 1
    clock.now = 1900
    with pytest.raises(ValueError):
        session.require(session.generation, session.version)
    session.touched = 8199
    clock.now = 8199
    assert session.remaining() == 1
    clock.now = 8200
    assert session.remaining() == 0
