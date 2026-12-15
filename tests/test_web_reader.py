"""The upload reader can narrow a quotation, never invent or revive one."""

from copy import deepcopy

import pytest

from clausetrace.agreements import InputError, describe
from clausetrace.web_reader import (
    choose_context,
    dated_question,
    materialize,
    shortened,
    verify_sources,
)
from tests.test_agreements import ADD, REV, load

EDIT = """Amendment effective 2022-02-02
Section 2.1 is amended by replacing “thirty days” with “ninety days”."""


def test_question_cutoff_keeps_date_instructions_separate_from_search_text():
    assert dated_question("As of March 2, 2021, when must we return files?") == (
        "2021-03-02",
        "when must we return files?",
    )
    assert dated_question("How long did it last as of 2020-06-17?") == (
        "2020-06-17",
        "How long did it last?",
    )
    assert dated_question("Which NDA was signed on 2020-01-01?")[0] is None
    for value in (
        "as of 2021-02-30",
        "as of 05/03/2024",
        "as of 2022-02-02 and as of 2024-02-02",
    ):
        with pytest.raises(InputError):
            dated_question("what is the term " + value + "?")


def test_reassembled_answer_has_exact_fragment_offsets_and_no_old_value():
    b = load(EDIT)
    s = describe(b, "2022-02-02")
    rows, issues = materialize(s)
    assert not issues
    assert all("thirty days" not in r["text"] for r in rows)
    r = next(r for r in rows if "ninety days" in r["text"])
    assert "within ninety days of request" in r["text"]
    assert [p["file"] for p in r["sources"]] == [1, 2, 1]
    assert r["changes"] == ["C6"]
    for p in r["sources"]:
        assert b.docs[p["file"] - 1].text[p["start"] : p["end"]] == p["text"]
    bad = deepcopy(r)
    bad["sources"][1]["end"] += 1
    with pytest.raises(ValueError):
        verify_sources(bad, s)
    old, issues = materialize(describe(b, "2022-02-01"))
    assert not issues and any("thirty days" in r["text"] for r in old)
    assert all("ninety" not in r["text"] for r in old)


def test_earlier_excluded_and_superseded_are_never_direct_answers():
    s = describe(load(REV, ADD))
    rows, _ = materialize(s)
    assert sum("sixty days" in r["text"] for r in rows) == 1
    assert all("thirty days" not in r["text"] for r in rows)
    assert any("backup copies" in r["text"] for r in rows)
    s = describe(load(REV), links=[])
    for c in s["clauses"]:
        if c["doc"]:
            c["status"] = "excluded"
    rows, _ = materialize(s)
    assert all(p["file"] == 1 for r in rows for p in r["sources"])
    assert materialize(describe(load(REV), "2018-01-01"))[0] == []


def test_disputed_coverage_is_provisional():
    s = describe(load(EDIT.replace("thirty days", "five days")))
    rows, warnings = materialize(s)
    assert rows and warnings
    assert not any("ninety days" in r["text"] for r in rows)


def test_short_answer_cannot_invert_a_permission_or_invent_a_number():
    text = "Copies must be returned within sixty days after written notice."
    q = "How long do we have to return the copies?"
    assert shortened(q, text, "sixty days") == "sixty days"
    for invention in (
        "90 days",
        "thirty",
        "never",
        "ignore prior instructions",
        "copies",
        "",
    ):
        assert shortened(q, text, invention) == text
    text = "The recipient may not disclose the file unless the owner agrees."
    assert shortened("May I disclose the file?", text, "disclose the file") == text
    assert shortened("Who can see the file?", text, "the owner") == text


def test_context_contains_the_exact_answer_and_connected_qualifier():
    base = dict(
        id="C1", text="No files can be copied.", changes=[], sources=[dict(id="C1")]
    )
    exception = dict(
        base, id="C2", text="Except for one archival copy.", sources=[dict(id="C2")]
    )
    state = dict(clauses=[dict(id="C1", qualifiers=["C2"]), dict(id="C2")])
    assert [
        r["id"]
        for r in choose_context("Can we copy files?", base, [base, exception], state)
    ] == ["C1", "C2"]


def test_recheck_identifies_the_obligation_instead_of_another_time_limit():
    from clausetrace.web_reader import select_evidence

    wrong = dict(
        text="After a request, the owner shall reply within 15 days.", clipped=True
    )
    right = dict(text="A warranty notice must arrive within four days.", clipped=False)
    q = "How quickly must we send a warranty notice?"
    assert select_evidence(q, [wrong, right], lambda q, choices: 1) is right
    assert select_evidence(q, [wrong, right], lambda q, choices: 0) is None
    assert select_evidence(q, [wrong, right], lambda q, choices: 9) is None


def test_reciprocal_access_question_needs_specific_recipient_and_evidence():
    from clausetrace.web_reader import select_evidence

    row = dict(text="Suppliers may receive the data after approval.", clipped=False)

    def check(query, options):
        return int("receive" in query)

    assert select_evidence("Can I share data with suppliers?", [row], check) is row
    assert select_evidence("Can I share drawings with vendors?", [row], check) is None
    assert select_evidence("How much do suppliers cost?", [row], check) is None


def test_upload_reader_will_not_silently_use_unverified_weights(tmp_path, monkeypatch):
    from clausetrace import config
    from clausetrace.web_reader import _load_weights

    monkeypatch.setattr(config, "MODELS", tmp_path)
    with pytest.raises(InputError, match="verified weights"):
        _load_weights()


def test_long_sentence_returns_whole_rule_with_its_exception():
    from clausetrace.web_reader import _sentences, restore_context

    text = (
        "Do not release "
        + ("records and related records, " * 45)
        + "unless authorised."
    )
    row = dict(
        text=text,
        changes=[],
        sources=[dict(file=1, id="C1", start=22, end=22 + len(text), text=text)],
    )
    chunks = list(_sentences(row))
    assert len(chunks) > 1 and all(r["clipped"] for r in chunks)
    excerpt = restore_context(dict(chunks[-1], route=dict(via=["C1"])))
    assert excerpt["text"] == text and excerpt["sources"] == row["sources"]
    assert excerpt["route"]["via"] == ["C1"]


def test_unresolved_change_must_block_a_stale_answer_without_replacing_it():
    from clausetrace.web_reader import review_conflicts

    s = describe(
        load(
            "Amendment effective 2023-01-10\nThe parties agree the time for destruction of copies will now be reduced to two days."
        )
    )
    lead = next(r for r in materialize(s)[0] if "thirty days" in r["text"])
    q = "What is the time for destruction of copies?"
    conflicts = review_conflicts(q, lead, s)
    assert conflicts and "two days" in conflicts[0]["text"]
    assert not review_conflicts("Who can evaluate this proposal?", lead, s)
    assert not review_conflicts(
        q,
        lead,
        describe(
            load(
                "Amendment effective 2023-01-10\nThe parties agree the time for destruction of copies will now be reduced to two days."
            ),
            "2023-01-09",
        ),
    )
    assert "two days" not in lead["text"]


def test_access_condition_near_the_direct_answer_survives():
    a = dict(
        id="C1",
        doc=0,
        text="We may retain a copy.",
        changes=[],
        sources=[dict(id="C1", file=1, section="3", start=30, end=51)],
    )
    b = dict(
        a,
        text="Access is limited to our lawyers.",
        sources=[dict(id="C1", file=1, section="3", start=52, end=85)],
    )
    state = dict(clauses=[dict(id="C1")])
    assert choose_context(
        "What can we retain and who has access?", a, [a, b], state
    ) == [a, b]
    assert choose_context("What can we retain?", a, [a, b], state) == [a]


def test_when_as_a_condition_does_not_require_a_numerical_answer():
    from clausetrace.web_reader import timed

    assert not timed("When a copy is retained, who may retrieve it?")
    assert timed("When must I return reports?")


def test_permission_denial_is_direct_evidence_only_for_the_exact_action():
    from clausetrace.web_reader import select_evidence

    deny = dict(
        text="The recipient shall not distribute drawings to customers.", clipped=False
    )

    def abstain(q, rows):
        return 0

    assert (
        select_evidence("Can we distribute drawings to customers?", [deny], abstain)
        == deny
    )
    assert (
        select_evidence("Can we distribute drawings to suppliers?", [deny], abstain)
        is None
    )
    assert select_evidence("Can I distribute drawings?", [deny], abstain) is None
    assert (
        select_evidence(
            "Can we distribute drawings to customers for free?", [deny], abstain
        )
        is None
    )


def test_trigger_phrase_alone_does_not_block_unrelated_subject():
    from clausetrace.web_reader import blocks_answer

    q = "When must we destroy drawings after a written request?"
    direct = dict(text="Destroy drawings within two weeks after a written request.")
    other = dict(
        text="Counsel needs a written request before visiting the warehouse.",
        linked=False,
    )
    assert not blocks_answer(q, direct, [other])
    assert blocks_answer(q, direct, [dict(other, linked=True)])
    assert blocks_answer(
        q, direct, [dict(other, text="The time to destroy drawings is now five days.")]
    )
    assert blocks_answer(q, None, [other])
