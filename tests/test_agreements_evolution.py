import base64
from collections import defaultdict

import pytest

from clausetrace.agreements import describe, read_sources
from clausetrace.contract_reader import ContractReader

ORIGINAL = """Agreement made this 8th day of July, 2018 (the “Effective Date”).
1. The recipient may only conduct product testing.
2. Reports must be returned in ten days.
3. Imports are prohibited.
4. All designs remain the property of the author.
5. Destruction must be certified in writing."""


def bundle(*texts):
    return read_sources(
        [
            dict(name=f"doc{i}.txt", data=base64.b64encode(t.encode()).decode())
            for i, t in enumerate(texts)
        ]
    )


def state(*more, day=None):
    return describe(bundle(ORIGINAL, *more), day)


def test_signature_dates_do_not_come_from_the_recital():
    rev = """Amendment to the agreement dated July 8, 2018.
The amendment is effective on the last date signed below.
Section 3 is deleted in its entirety.
Date: 18-Feb-2024   |   Date: 02/21/2024"""
    b = bundle(ORIGINAL, rev)
    assert [(d.effective, d.basis) for d in b.docs] == [
        ("2018-07-08", "effective"),
        ("2024-02-21", "effective"),
    ]
    assert describe(b, "2024-02-20")["changes"][0]["status"] == "future"
    assert describe(b, "2024-02-21")["changes"][0]["status"] == "applied"


def test_ambiguous_signature_and_missing_date_require_confirmation():
    rev = """Amendment to the Agreement dated July 8, 2018.
Effective on the last date signed below.
Section 1 is removed.
Date: 04/07/2023 | Date: 04/08/2023"""
    assert state(rev)["changes"][0]["status"] == "review"
    assert (
        state("Amendment to the agreement dated July 8, 2018. Section 2 is deleted.")["changes"][0][
            "status"
        ]
        == "review"
    )


def test_later_reference_does_not_overwrite_amendment_date():
    rev = """This amendment is entered into as of October 21, 2022 between the parties to the confidentiality agreement effective July 8, 2018.
Section 3 is deleted."""
    d = state(rev)
    assert d["documents"][1]["effective"] == "2022-10-21"
    assert d["changes"][0]["status"] == "applied"


def test_retroactive_effect_has_distinct_evidence():
    rev = """Amendment dated as of June 7, 2024 (the “Amendment Effective Date”).
The parties agree to amend the NDA as follows and deemed to be effective as of April 4, 2024:
Section 2 is deleted."""
    assert state(rev, day="2024-04-03")["changes"][0]["status"] == "future"
    s = state(rev, day="2024-04-04")
    assert s["documents"][1]["effective"] == "2024-06-07"
    op = s["changes"][0]
    assert op["date"] == "2024-04-04" and op["status"] == "applied" and "April 4" in op["date_quote"]


def test_separate_operations_and_limit_scope():
    rev = """Amendment effective 2022-03-01
The parties agree by deleting Section 3 in its entirety. In addition, Section 2 is amended to read in its entirety as follows:
“2. Reports must be returned within a week unless the author consents otherwise.”
2. Ratification. All other provisions remain binding.
The following sentence is hereby added to the end of Section 1: Testing is permitted indoors only."""
    s = state(rev)
    assert [(x["target"], x["kind"], x["status"]) for x in s["changes"]] == [
        ("3", "removes", "applied"),
        ("2", "replaces", "applied"),
        ("1", "adds", "applied"),
    ]
    assert not any("Ratification" in c["text"] and c["status"] == "active" for c in s["clauses"])


def test_renumber_preserves_source_and_subsequent_reference():
    move = "Effective August 8, 2020\nSection 5 is hereby renumbered as Section 8."
    rev = "Effective September 9, 2021\nSection 8 is replaced as follows: No certification is required."
    old = state(rev, move, day="2021-02-02")
    moved = next(c for c in old["clauses"] if "certified" in c["text"])
    assert moved["section"] == "8" and moved["source_section"] == "5" and moved["status"] == "active"
    new = state(rev, move)
    assert new["changes"][-1]["previous"] == [moved["id"]]
    assert next(c for c in new["clauses"] if c["id"] == moved["id"])["status"] == "superseded"
    assert state(move.replace("Section 8", "Section 4"))["changes"][0]["status"] == "review"


def test_multiple_moves_and_reuse_vacated_number():
    s = state("""Effective August 8, 2020
A new Section 4 is hereby added as follows:
4. Local permits must be obtained.
Sections 4 and 5 are renumbered as Sections 5 and 6, respectively.""")
    assert next(c["section"] for c in s["clauses"] if "property" in c["text"]) == "5"
    assert next(c["section"] for c in s["clauses"] if "certified" in c["text"]) == "6"
    assert any(
        c["status"] == "active" and c["section"] == "4" and "permits" in c["text"] for c in s["clauses"]
    )


def test_letter_header_suggested_when_not_accepted():
    s = state("April 22, 2024\nAmendment to agreement dated July 8, 2018\nSection 2 is deleted.")
    assert s["documents"][1]["basis"] == "suggested" and s["changes"][0]["status"] == "review"


def test_split_exception_evidence_stays_in_scope(monkeypatch):
    rows = [
        dict(id=str(i), text=t, section="9", doc=0, status=st, path=[str(i)])
        for i, (t, st) in enumerate(
            [
                ("The receiving party must return the molds within nine business days.", "active"),
                ("However, molds retained for inspection need not be returned.", "active"),
                ("Except for transport, the old period was sixty days.", "superseded"),
            ]
        )
    ]
    reader = ContractReader.__new__(ContractReader)
    monkeypatch.setattr(reader, "rank", lambda q, st: (rows[:2], defaultdict(list)))
    monkeypatch.setattr(reader, "_pick", lambda q, r: 1)
    result = reader.ask(
        "How quickly must we return molds, and what exceptions apply?", dict(clauses=rows, changes=[])
    )
    assert result["selected"] == "0" and result["support"] == ["1"]


def test_unrelated_question_does_not_become_an_answer(monkeypatch):
    reader = ContractReader.__new__(ContractReader)
    rows = [
        dict(
            id="x",
            text="All notebooks must be returned to the author.",
            doc=0,
            path=["x"],
            status="active",
        )
    ]
    monkeypatch.setattr(reader, "rank", lambda q, st: (rows, defaultdict(list)))
    monkeypatch.setattr(reader, "_pick", lambda q, r: 0)
    result = reader.ask("When is the next bank holiday?", dict(clauses=rows, changes=[]))
    assert result["selected"] is None and result["selection"] == "abstained"


def test_temporal_instruction_does_not_leak_to_another_target():
    rev = """Amendment effective October 16, 2024
Section 3 is deleted with effect from May 1, 2024.
Section 5 is deleted."""
    s = state(rev, day="2024-07-01")
    assert [(c["target"], c["status"]) for c in s["changes"]] == [("3", "applied"), ("5", "future")]


def test_existing_number_cannot_be_reused_without_vacating_it():
    s = state("Effective July 19, 2020\nA new Section 2 is added as follows: No audits.")
    assert s["changes"][0]["status"] == "review"


@pytest.mark.parametrize("verify,selection", [(0, "abstained"), (1, "verified")])
def test_focus_check_respects_model_abstentions(monkeypatch, verify, selection):
    reader = ContractReader.__new__(ContractReader)
    rows = [
        dict(
            id="x",
            text="All samples must be returned in three months.",
            doc=0,
            path=["x"],
            status="active",
        ),
        dict(id="y", text="Other payments are due in two days.", doc=0, path=["y"], status="active"),
    ]
    monkeypatch.setattr(reader, "rank", lambda q, st: (rows, defaultdict(list)))
    choices = iter([0, verify])
    monkeypatch.setattr(reader, "_pick", lambda q, r: next(choices))
    result = reader.ask("How soon must samples be returned?", dict(clauses=rows, changes=[]))
    assert result["selection"] == selection
    assert result["initial_selected"] is None
    assert result["selected"] == ("x" if verify else None)


def test_supplement_has_its_own_section_numbers():
    rev = """Amendment made as of June 18, 2024.
This amendment supplements and does not supersede the existing agreement.
1. A separate team shall perform inspections.
2. The team may review the workshop but not any laboratory."""
    today = state(rev)
    assert today["changes"][0]["kind"] == "supplements"
    assert today["changes"][0]["status"] == "applied"
    assert all(c["status"] == "active" for c in today["clauses"] if c["doc"] == 0)
    workshop = next(c for c in today["clauses"] if "workshop" in c["text"])
    assert workshop["status"] == "active" and workshop["section"] == "2"
    further = state(rev, "Amendment effective October 20, 2024\nSection 2 of the Agreement is deleted.")
    assert workshop["id"] not in further["changes"][-1]["previous"]


def test_no_partial_replacement_within_section():
    rev = """Amendment made as of June 18, 2024.
Section 2 is hereby amended such that the final paragraph thereof is replaced as follows:
“Reports must be returned within two weeks.”"""
    s = state(rev)
    assert s["changes"][0]["kind"] == "modifies"
    assert next(c for c in s["clauses"] if c["section"] == "2" and c["doc"] == 0)["status"] == "active"


def test_preexisting_date_and_later_deadline_do_not_become_signing_date():
    rev = """Amendment to the NDA dated July 8, 2018.
Section 1 is replaced as follows: Licenses shall be effective as of October 9, 2025."""
    assert state(rev)["documents"][1]["effective"] is None


def test_multi_rename_conflict_is_atomic():
    rev = """Effective August 8, 2020
Sections 4 and 5 are renumbered as Sections 7 and 8, respectively."""
    other = "Effective August 8, 2020\nSection 5 is deleted."
    assert all(c["status"] == "review" for c in state(rev, other)["changes"])


def test_selected_replacement_exposes_full_lineage(monkeypatch):
    s = state(
        "Effective August 8, 2020\nSection 5 is renumbered as Section 8.",
        "Effective August 9, 2021\nSection 8 is replaced in its entirety as follows: Certificates are optional.",
    )
    moves, update = s["changes"]
    by_id = {c["id"]: c for c in s["clauses"]}
    links = defaultdict(list)
    for ch in s["changes"]:
        for k in ch["previous"] + ch["passages"]:
            links[k].append(ch)
    row = by_id[update["instruction"]]
    reader = ContractReader.__new__(ContractReader)
    monkeypatch.setattr(reader, "rank", lambda q, st: ([dict(**row, path=[row["id"]])], links))
    monkeypatch.setattr(reader, "_pick", lambda q, r: 1)
    result = reader.ask("Do we need certificates?", s)
    assert result["changes"] == [moves["instruction"], update["instruction"]]
    assert not set(result["support"]) & set(update["previous"])


def test_negative_clauses_do_not_reactivate():
    s = state(
        "Effective January 15, 2023\nSection 3 is deleted.",
        "Effective December 22, 2024\nSection 3 is amended as follows: Imports are permitted.",
    )
    assert s["changes"][-1]["status"] == "review"
    assert not any(c["section"] == "3" and c["status"] == "active" for c in s["clauses"])
