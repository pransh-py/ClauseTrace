"""The impact queue is evidence triage. None of the outcomes confer permission."""

import base64

import pytest

from clausetrace.agreements import InputError, describe, read_sources
from clausetrace.clause_versions import version_edges
from clausetrace.contract_impact import Register, extend_bundle

BASE = """Confidentiality agreement effective January 1, 2025
1. “Specialists” means auditors and consultants.
2. The recipient may disclose reports to Specialists without written consent.
3. The recipient may share projections with tax advisers under separate cover.
4. All notes shall be destroyed within twenty days."""
AMEND = """Amendment effective June 1, 2025
Section 2 is deleted in its entirety and replaced with the following:
2. The recipient may disclose reports to Specialists only with prior written consent."""
FACTS = {"recipient": "Auditors", "file": "Reports", "reason": "Audit"}


def files(*texts):
    return [
        {"name": f"doc{idx}.txt", "data": base64.b64encode(t.encode()).decode()}
        for idx, t in enumerate(texts)
    ]


def snapshot(*edits, day="2025-06-01"):
    result = describe(read_sources(files(BASE, *edits)), day)
    result["version_edges"] = [
        dict(src=a, kind=k, dst=b) for a, k, b in version_edges(result["changes"])
    ]
    for c in result["clauses"]:
        c["references"] = ["C2"] if c["id"] == "C3" else []
        c["qualifiers"] = []
    return result


def save(reg, state, *ids, **override):
    reg.track(
        state,
        {**FACTS, "grounds": list(ids), **override},
        {"selected": "C3", "support": []},
    )


def test_replay_two_grounds_and_independent_request():
    s = snapshot(AMEND, day="2025-05-31")
    r = Register()
    save(r, s, "C3", "C4")
    save(r, s, "C4", file="Projections")
    a, b = r.report(snapshot(AMEND))
    assert a["status"] == "changed" and b["status"] == "unchanged"
    assert [g["changed"] for g in a["grounds"]] == [True, False]
    assert a["events"][0]["target"] == "2"
    assert "prior written consent" in a["events"][0]["after"]
    assert "without written consent" in a["events"][0]["before"]
    assert r.report(s)[0]["status"] == "unchanged"
    assert Register().report(s) == []


def test_indirect_and_cyclic_reference():
    edit = "Amendment effective June 1, 2025\nSection 1 is deleted in its entirety and replaced with the following:\n1. “Specialists” means consultants only."
    old = snapshot()
    old["clauses"][1]["references"] = ["C3"]
    r = Register()
    save(r, old)
    item = r.report(snapshot(edit))[0]
    assert item["status"] == "changed" and item["events"][0]["path"] == ["C3", "C2"]


def test_unresolved_or_no_source_never_unchanged():
    bad = "Amendment effective June 1, 2025\nSection 39 is hereby deleted."
    r = Register()
    save(r, snapshot(), "C3")
    assert r.report(snapshot(bad))[0]["status"] == "review"
    r.track(snapshot(), FACTS, {"selected": None, "support": []})
    assert r.report(snapshot())[1]["status"] == "review"


def test_removed_clause_and_reversed_date():
    edit = "Amendment effective June 1, 2025\nSection 3 is hereby deleted."
    r = Register()
    save(r, snapshot(), "C4")
    assert r.report(snapshot(edit))[0]["status"] == "changed"
    r = Register()
    new = snapshot(AMEND)
    cid = next(c["id"] for c in new["clauses"] if "only with prior" in c["text"])
    save(r, new, cid)
    res = r.report(snapshot(AMEND, day="2025-03-01"))[0]
    assert res["status"] == "changed" and "without written" in res["events"][0]["after"]


def test_guard_invalid_reference_and_forget():
    r = Register()
    for grounds in (["C999"], ["C3", "C3"], ["C6"], [None]):
        with pytest.raises(InputError):
            save(r, snapshot(AMEND, day="2025-03-01"), *grounds)
    with pytest.raises(InputError):
        save(r, snapshot(), "C3", file="")
    save(r, snapshot(), "C3")
    row = r.report(snapshot())[0]
    with pytest.raises(InputError):
        r.remove("missing")
    r.remove(row["id"])
    assert not r.report(snapshot())


def test_extension_preserves_passage_identity():
    orig = read_sources(files(BASE))
    assert len(extend_bundle(orig, files(BASE, AMEND)).docs) == 2
    for f in (
        files(BASE),
        files(BASE.replace("Specialists", "Partners"), AMEND),
        files(BASE, BASE),
    ):
        with pytest.raises(InputError):
            extend_bundle(orig, f)


def test_no_model_claim_can_override_ground_scope():
    r = Register()
    s = snapshot()
    save(r, s, "C4")
    row = r.report(snapshot(AMEND))[0]
    assert not row["events"] and row["grounds"][0]["changed"] is False
    assert not {"allowed", "ready", "approved", "permission"}.intersection(row)


def test_new_obligation_without_predecessor_is_a_cue():
    r = Register()
    save(r, snapshot(), "C3", reason="Outsourced transcription")
    edit = "Amendment effective June 1, 2025\nNew Section 8 is added as follows:\n8. Outsourced transcription requires written permission."
    status = r.report(snapshot(edit))[0]
    assert status["status"] == "review"
    assert status["possible"]


def test_separate_lives_and_date_rollback():
    r = Register()
    save(r, snapshot(), "C4", recipient="External reviewer")
    edit = "Amendment effective May 1, 2025\nSection 3 is amended by replacing “tax advisers” with “employees”."
    edit2 = "Amendment effective June 1, 2025\nSection 3 is amended by replacing “employees” with “contractors”."
    updated = r.report(snapshot(edit, edit2))[0]
    assert updated["total"] == 2
    assert "contractors" in updated["events"][-1]["after"]
    assert "employees" in r.report(snapshot(edit, edit2, day="2025-05-21"))[0]["events"][0]["after"]
    assert r.report(snapshot())[0]["total"] == 0


def test_capacity_and_separation():
    a, b = Register(), Register()
    s = snapshot()
    for i in range(24):
        save(a, s, "C3", file=str(i))
    with pytest.raises(InputError):
        save(a, s, "C3")
    assert len(a.report(s)) == 24 and not b.report(s)
    with pytest.raises(InputError):
        b.remove(a.report(s)[0]["id"])


def test_reference_to_replaced_definition_reaches_its_new_version():
    first = "Amendment effective March 1, 2025\nSection 1 is deleted in its entirety and replaced with the following:\n1. “Specialists” means consultants only."
    second = "Amendment effective June 1, 2025\nSection 1 is deleted in its entirety and replaced with the following:\n1. “Specialists” means staff only."
    r = Register()
    old = snapshot(first)
    old["clauses"][2]["dependencies"] = ["C2"]
    old["clauses"][2]["references"] = []
    save(r, old, "C3")
    decision = r.report(snapshot(first, second))[0]
    assert decision["events"][0]["path"][0] == "C3"
    assert "staff only" in decision["events"][0]["after"]


def test_new_two_word_recipient_is_not_hidden_by_repeated_mentions():
    s = snapshot()
    r = Register()
    change = """Amendment effective June 1, 2025
Section 2 is replaced in its entirety with the following:
2. Research partners require written approval.
Research partners may keep one copy. Research partners must destroy drafts."""
    new = snapshot(change)
    # The phrase also occurs in two other paragraphs. Word rarity alone
    # is not sufficient to detect the new provision.
    for state in (s, new):
        for c in state["clauses"][:2]:
            c["text"] += " Research partners are defined separately."
    save(r, s, "C4", recipient="Research partners")
    assert r.report(new)[0]["status"] == "review"


def test_partial_change_does_not_turn_retained_words_into_new_restrictions():
    r = Register()
    save(r, snapshot(), "C4", recipient="Consultants", reason="Vendor review")
    amended = "Amendment effective May 1, 2025\nSection 1 is amended by replacing “auditors” with “employees”."
    state = snapshot(amended)
    assert state["changes"][0]["status"] == "applied"
    assert r.report(state)[0]["status"] == "unchanged"


@pytest.mark.parametrize(
    "subject",
    ["Section 2 of the Mutual\nAgreement", "Section 2 of this Agreement\n", "Section 2\n"],
)
def test_wrapped_instruction_links_to_the_same_earlier_ground(subject):
    edit = (
        "Amendment effective June 1, 2025\n"
        + subject
        + " shall be amended and replaced in its entirety as follows:\n"
        + "2. Only employees may receive reports."
    )
    result = snapshot(edit)
    reg = Register()
    save(reg, snapshot(), "C3")
    item = reg.report(result)[0]
    assert item["status"] == "changed"
    assert [e["target"] for e in item["events"]] == ["2"]
    assert "Only employees" in item["events"][0]["after"]
    doc = read_sources(files(BASE, edit))
    instruction = next(c for c in doc.clauses if c.id == item["events"][0]["instruction"])
    assert edit[instruction.start : instruction.end] == instruction.text
    assert subject.strip() in instruction.text


def test_do_not_cross_a_paragraph_or_shift_a_separate_edit_to_an_earlier_subject():
    header = "Amendment effective June 1, 2025\nSection 2 of this Agreement"
    unrelated = snapshot(header + "\n\nThis letter shall be amended only in writing.")
    assert not any(c["status"] == "applied" for c in unrelated["changes"])
    different = snapshot(header + "\nThis letter shall be amended only in writing.")
    assert not any(c["status"] == "applied" for c in different["changes"])
    other = snapshot(header + "\nSection 4 shall be deleted in its entirety.")
    assert [c["target"] for c in other["changes"] if c["status"] == "applied"] == ["4"]
