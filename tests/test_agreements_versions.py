import base64

import pytest

from clausetrace.agreements import describe, read_sources

BASE = """Agreement effective 2017-01-01.
1. Use. Evaluation only.
2. Definition. Protected material includes all reports.

However, public records remain outside this definition.
3. Term. This license lasts ten years. Audits continue for two years.
4. Fees. A monthly charge of five dollars applies.
5. Factory rules cannot be changed informally."""


def build(*docs):
    return read_sources(
        [
            dict(name=f"file{i}.txt", data=base64.b64encode(t.encode()).decode())
            for i, t in enumerate(docs)
        ]
    )


def edits(*revs, day=None):
    return describe(build(BASE, *revs), day)


def verify_links(s):
    idx = {c["id"]: c for c in s["clauses"]}
    for ch in s["changes"]:
        if "version" not in ch:
            continue
        v = ch["version"]
        parts = []
        for p in v["pieces"]:
            c = idx[p["id"]]
            assert c["start"] <= p["start"] < p["end"] <= c["end"]
            parts.append(p["join"] + c["text"][p["start"] - c["start"] : p["end"] - c["start"]])
        assert "".join(parts) == v["text"]


def test_sentence_edits_chain_without_losing_surviving_text():
    a = "Effective May 15, 2021\nThe first sentence of Section 3 is replaced as follows:\n“This license lasts seven years.”"
    b = "Effective May 20, 2022\nSection 3 is amended to replace the first sentence of such section with the following: “This license lasts four months.”"
    now = edits(b, a)
    assert [x["status"] for x in now["changes"]] == ["applied", "applied"]
    current = now["changes"][-1]["version"]
    assert "four months" in current["text"] and "Audits continue" in current["text"]
    assert not any(x in current["text"] for x in ("seven years", "ten years"))
    assert "seven years" in edits(a, b, day="2022-05-19")["changes"][0]["version"]["text"]
    assert now["changes"][0]["valid_until"] == "2022-05-20"
    verify_links(now)


def test_only_first_paragraph_replaced_and_exception_retained():
    s = edits("""Amendment effective August 20, 2022
Section 2 is hereby amended and replaced in its entirety by replacement of the first paragraph of Section 2 with the following paragraph:
2. Definition. All field notes are protected.
In the event of a conflict this amendment controls.""")
    change = s["changes"][0]
    assert change["kind"] == "modifies"
    assert "public records" in change["version"]["text"]
    assert "all reports" not in change["version"]["text"]
    assert "conflict" not in change["version"]["text"]
    assert next(c["status"] for c in s["clauses"] if "public records" in c["text"]) == "active"
    verify_links(s)


def test_terms_match_only_current_words():
    a = "Effective May 15, 2021\nSection 4 is amended by replacing “five dollars” with “six dollars”."
    b = "Effective May 20, 2022\nSection 4 is amended by replacing “six dollars” with “eight dollars”."
    c = "Effective May 20, 2023\nSection 4 is amended by replacing “five dollars” with “one dollar”."
    s = edits(a, b, c)
    assert [x["status"] for x in s["changes"]] == ["applied", "applied", "review"]
    assert s["changes"][1]["version"]["text"] == "4. Fees. A monthly charge of eight dollars applies."
    verify_links(s)


def test_substitution_spanning_existing_version_pieces():
    a = "Effective May 15, 2021\nSection 4 is amended by replacing “five” with “six”."
    b = "Effective May 20, 2022\nSection 4 is amended by replacing “six dollars” with “eight euros”."
    s = edits(a, b)
    assert s["changes"][1]["version"]["text"].endswith("eight euros applies.")
    verify_links(s)


def test_unknown_sentence_cannot_replace_a_whole_section():
    s = edits(
        "Effective May 15, 2021\nThe third sentence of Section 3 is replaced as follows: No audits."
    )
    assert s["changes"][0]["status"] == "review"
    assert not any(c["status"] == "superseded" for c in s["clauses"])


def test_repeated_edits_do_not_extend_to_signatures():
    s = edits("""Effective May 15, 2021
Section 4 is revised to read:
“Charge” means six dollars.
2. This amendment shall take effect immediately.
3. Counterparts. This document may be executed electronically.
IN WITNESS WHEREOF, duly signed.""")
    assert "six dollars" in s["changes"][0]["version"]["text"]
    assert not any(c["status"] == "active" and "Counterparts" in c["text"] for c in s["clauses"])


def test_instrument_header_beats_recited_agreement_date():
    s = edits("""This amendment is made as of March 8, 2019 to that certain Agreement (the “Agreement”), dated as of January 1, 2017.
Section 2 is deleted.""")
    assert s["documents"][1]["effective"] == "2019-03-08"


def test_amendment_number_date_and_spaced_signature_columns():
    s = edits("""Amendment No. 2 Date: |   | June 19^{th}, 2021
Original Agreement dated January 1, 2017.
Section 1 is deleted.""")
    assert s["documents"][1]["effective"] == "2021-06-19"
    s = edits("""This amendment is effective as of the date of last signature below.
Section 1 is deleted.
Date:  |   | January 11, 2021   |   | Date:   |   | January 13, 2021""")
    assert s["documents"][1]["effective"] == "2021-01-13"


def test_definition_change_and_authority_references():
    orig = """Agreement effective 2020-01-01.
1. “Item” means a recording.
2. Items must be encrypted."""
    rev = """Amendment effective April 12, 2021.
The definition of “Item” is revised to read, in its entirety, as follows:
“Item” means a photograph.
No reference to the amendment need be made in any instrument referring to sections of the agreement as amended."""
    s = describe(build(orig, rev))
    assert len(s["changes"]) == 1 and s["changes"][0]["target"] == "1"
    assert s["changes"][0]["status"] == "applied"
    assert "photograph" in s["changes"][0]["version"]["text"]


@pytest.mark.parametrize("unit", ["Section", "Paragraph"])
def test_add_after_number_with_own_scope(unit):
    s = edits(f"""Effective June 21, 2024
The agreement is amended by adding the following language as a new {unit} 6:
“6. Repair records must be retained in the warehouse.”""")
    assert s["changes"][0]["target"] == "6"
    assert s["changes"][0]["status"] == "applied"


@pytest.mark.asyncio
async def test_version_edges_are_read_back_for_only_the_applicable_range():
    from types import SimpleNamespace

    from clausetrace.contract_graph import ContractGraph, Extractor

    b = build(
        BASE,
        "Effective May 20, 2021\nSection 4 is amended by replacing “five dollars” with “eight euros”.",
        "Effective May 20, 2022\nSection 4 is amended by replacing “eight euros” with “twelve euros”.",
    )
    ex = Extractor(b)
    await ex.extract(SimpleNamespace(text=ex.text))
    graph = ContractGraph.__new__(ContractGraph)
    graph.extractor = ex
    graph.bundle = b
    graph.ids = {str(i): t for i, t in enumerate(ex.expected)}
    rows = [dict(id=k, src=a, kind=rel, dst=z) for k, (a, rel, z) in graph.ids.items()]

    class Mirror:
        async def run_cypher(self, *args):
            return SimpleNamespace(rows=rows)

    graph.graph = Mirror()
    day = await graph.snapshot("2021-06-01")
    assert not any(r["kind"] == "FOLLOWS_VERSION" for r in day["version_edges"])
    now = await graph.snapshot("2022-05-20")
    assert any(r["kind"] == "FOLLOWS_VERSION" for r in now["version_edges"])
    assert any(r["kind"] == "RETAINS_TEXT" for r in now["version_edges"])
    rows[:] = [row for row in rows if row["kind"] != "FOLLOWS_VERSION"]
    with pytest.raises(RuntimeError, match="snapshot"):
        await graph.snapshot()


def test_same_day_disjoint_quote_swaps_and_duplicate_wording_blocked():
    s = edits("""Effective April 30, 2025
Section 4 is amended by replacing “five dollars” with “ten yen”.
Section 4 is amended by replacing “monthly” with “annual”.""")
    assert s["changes"][-1]["version"]["text"] == "4. Fees. A annual charge of ten yen applies."
    s = edits("Effective April 30, 2025\nSection 3 is amended by replacing “years” with “months”.")
    assert s["changes"][0]["status"] == "review"


def test_full_replacement_after_partial_retires_all_old_sources():
    s = edits(
        "Effective May 1, 2021\nSection 3 is amended by replacing “ten years” with “three months”.",
        "Effective May 1, 2022\nSection 3 is replaced as follows: Nothing survives.",
    )
    assert len(s["changes"][-1]["previous"]) == 2
    assert all(
        c["status"] == "superseded" for c in s["clauses"] if c["id"] in s["changes"][-1]["previous"]
    )
    assert s["changes"][-1]["version"]["text"] == "Nothing survives."


def test_letter_acceptance_and_blank_lines_outside_opening():
    s = edits("""June 19, 2021
Amendment to the original agreement dated January 1, 2017.
Section 5 is deleted.
Agreed and accepted
as of the 19^{th} day of June, 2021""")
    assert s["changes"][0]["status"] == "applied"


def test_version_for_preamble_and_separate_edit():
    b = build(
        """MUTUAL AGREEMENT
This agreement is effective 2020-05-12. The makers are referred to as sellers.
The makers wish to discuss the property. Their designs will remain private.
1. The property is not offered for sale.""",
        """Amendment effective 2021-02-10
The first sentence of the second paragraph of the Agreement is amended to read as follows:
The makers wish to discuss financing.
Section 1 is deleted.""",
    )
    s = describe(b)
    assert len(s["changes"]) == 2 and s["changes"][0]["status"] == "applied"
    assert "financing" in s["changes"][0]["version"]["text"]
    assert "designs will remain private" in s["changes"][0]["version"]["text"]


def test_numbered_list_insertion_keeps_distinct_bodies_and_renumbers():
    s = edits("""Amendment effective June 8, 2021
The following provisions are added as new paragraphs 4 and 5, respectively, and the subsequent paragraphs of the Agreement are renumbered in sequence accordingly:
“4. Trials require consent.
5. Retail buyers must pay in advance.”
All other terms remain unchanged.""")
    assert [(x["kind"], x["target"]) for x in s["changes"]] == [
        ("renumbers", "4"),
        ("renumbers", "5"),
        ("adds", "4"),
        ("adds", "5"),
    ]
    assert all(x["status"] == "applied" for x in s["changes"])
    assert next(c for c in s["clauses"] if "Factory" in c["text"])["section"] == "7"
    assert "Retail" not in s["changes"][2]["version"]["text"]


def test_ordinal_after_named_clause_and_inline_addition():
    s = edits(
        "Effective May 10, 2022\nA new Section 2 B shall be inserted as follows:\n2B. No animals are allowed."
    )
    assert s["changes"][0]["target"] == "2b"
    assert s["changes"][0]["status"] == "applied"


def test_duplicate_substitution_and_nonunique_definition_need_review():
    orig = "Effective May 1, 2019\n1. A vase is a vase.\n2. “Line” means wire.\n3. “Line” means thread."
    for r in [
        "Section 1 is amended by replacing “vase” with “pot”.",
        "The definition of “Line” is revised to read: “Line” means cord.",
    ]:
        assert describe(build(orig, "Effective July 8, 2024\n" + r))["changes"][0]["status"] == "review"


def test_partial_deletion_works_without_replacing_other_sentences():
    s = edits("Effective June 22, 2024\nThe last sentence of Section 3 is deleted.")
    assert s["changes"][0]["version"]["text"].strip().endswith("ten years.")
    assert "Audits" not in s["changes"][0]["version"]["text"]


def test_quoted_wording_is_never_retired_more_than_once():
    s = edits(
        "Effective June 22, 2024\nSection 3 is amended by deleting the words “ten” and replacing “two” with “six”."
    )
    assert s["changes"][0]["status"] == "review"


def test_vector_control_uses_cosine_and_same_passage_selection(monkeypatch):
    import numpy as np

    from scripts.compare_agreement_readers import DenseControl, coverage

    reader = DenseControl.__new__(DenseControl)
    reader.encoder = type("Encoder", (), {"encode": lambda *args: np.array([[1.0, 0.0]])})()
    bundle = build(BASE)
    reader.vectors = np.asarray([[0.0, 1.0]] * (len(bundle.clauses) - 1) + [[1.0, 0.0]])
    rows, _ = reader.rank("term?", {"source": bundle.clauses})
    assert rows[0]["id"] == bundle.clauses[-1].id
    monkeypatch.setattr(reader, "_pick", lambda q, r: 1)
    answer = reader.ask("Who can change factory rules?", dict(source=bundle.clauses, changes=[]))
    assert answer["selected"] == rows[0]["id"]
    idx = {r["id"]: r for r in rows}
    assert coverage(
        idx, dict(phrases=["factory rules"], evidence_document_index=0), [answer["selected"]]
    )
    assert not coverage(
        idx, dict(phrases=["factory rules"], evidence_document_index=1), [answer["selected"]]
    )


@pytest.mark.parametrize("verb", ["executed", "entered into"])
def test_deferred_effect_takes_priority_over_execution(verb):
    s = edits(
        f"This amendment is {verb} as of April 9, 2020, to become effective on April 30, 2020.\nSection 4 is deleted.",
        day="2020-04-20",
    )
    assert s["changes"][0]["status"] == "future"


def test_instruction_before_target_and_scope_sensitive_delete():
    s = edits(
        "Amendment effective June 11, 2024\nThe agreement is amended by replacing the first sentence of Section 3 with the following: “This license lasts six weeks.”"
    )
    assert s["changes"][0]["kind"] == "modifies"
    assert "six weeks" in s["changes"][0]["version"]["text"]
    assert "Audits" in s["changes"][0]["version"]["text"]


@pytest.mark.parametrize(
    "caption",
    ["Hours; Availability", "Delivery, Storage and Collection", "Acceptance & Payment"],
)
def test_compound_caption_is_not_an_operative_sentence(caption):
    base = f"""This agreement is effective 2019-01-02.
1. {caption}. Ship within four weeks. Keep receipts for three years.
2. Definitions remain unchanged."""
    a = """Effective 2020-10-09
The first sentence of Section 1 is replaced as follows:
“Ship within eight weeks.”"""
    s = describe(build(base, a))
    assert s["changes"][0]["version"]["text"] == (
        f"1. {caption}. Ship within eight weeks. Keep receipts for three years."
    )
    verify_links(s)


def test_standalone_caption_is_not_the_first_paragraph():
    orig = """Confidentiality Agreement effective 2017-03-12
2. Delivery.

Notify by telephone.

However, writing is acceptable in emergencies."""
    amendment = """Effective 2020-08-23
The first paragraph of Section 2 is replaced as follows:
“Notify in person.”"""
    s = describe(build(orig, amendment))
    text = s["changes"][0]["version"]["text"]
    assert (
        " ".join(text.split())
        == "2. Delivery. Notify in person. However, writing is acceptable in emergencies."
    )
    verify_links(s)


def test_preamble_sentence_follows_the_previous_replacement():
    base = """This Agreement is effective 2018-08-11.
The parties will explore a trial.
All drawings remain subject to this agreement.
1. Return all drawings when asked."""
    a = """Amendment effective 2019-08-12
The second sentence of the preamble of the Agreement is replaced as follows:
“The parties will explore a pilot.”"""
    b = a.replace("2019", "2023").replace("a pilot", "an upgrade")
    s = describe(build(base, b, a))
    first, last = s["changes"]
    assert [first["status"], last["status"]] == ["applied", "applied"]
    assert first["valid_until"] == last["date"] and last["predecessor"] == first["instruction"]
    final = last["version"]["text"]
    assert all(t in final for t in ("2018-08-11", "upgrade", "All drawings"))
    assert not any(t in final for t in ("trial", "pilot", "Return all"))
    verify_links(s)


def test_preamble_sentence_cannot_reach_into_the_recitals():
    orig = """This Agreement is effective 2019-04-01.
WHEREAS the parties own several warehouses.
1. Records must be returned."""
    a = """Effective 2020-01-15
The second sentence of the preamble of the Agreement is replaced as follows:
“Each party may retain copies.”"""
    assert describe(build(orig, a))["changes"][0]["status"] == "review"


def test_amendment_predicate_resets_the_referenced_agreement_date():
    a = """This Amendment to the Agreement dated January 1, 2017 (the “Original Agreement”) is made effective as of October 21, 2022 (the “Amendment Effective Date”).
Section 4 is deleted."""
    s = edits(a)
    assert s["documents"][1]["effective"] == "2022-10-21"
    assert s["changes"][0]["status"] == "applied"
    assert edits(a.replace("2017", "2018"))["changes"][0]["status"] == "review"


def test_plain_reference_without_an_instrument_date_stays_unresolved():
    a = """This amendment to the original agreement effective as of January 1, 2017 is approved by both parties.
Section 4 is deleted."""
    s = edits(a)
    assert s["documents"][1]["basis"] == "unknown"
    assert s["changes"][0]["status"] == "review"


@pytest.mark.parametrize("break_char", ["\n", " "])
def test_complete_preamble_replacement_retires_wrapped_text(break_char):
    orig = (
        "This agreement takes effect on 2019-01-01."
        + break_char
        + "The trial lasts one month.\n1. Keep samples private."
    )
    rev = """Amendment effective 2020-02-01
The preamble of the Agreement is replaced as follows:
“This agreement covers a four month trial.”"""
    s = describe(build(orig, rev))
    assert s["changes"][0]["status"] == "applied"
    assert all(c["status"] == "superseded" for c in s["clauses"] if "one month" in c["text"])
    assert next(c for c in s["clauses"] if "samples" in c["text"])["status"] == "active"


def test_unresolved_duration_is_not_an_automatic_version():
    s = edits("""Amendment effective 2020-08-15
Section 3 is amended to extend the license period to thirteen years.""")
    assert s["changes"][0]["status"] == "review"
    assert "version" not in s["changes"][0]


def test_sentence_case_caption_preserves_the_real_second_sentence():
    orig = """Agreement effective 2019-01-03.
2. Term and termination.

The term runs for two months. Notices must be posted."""
    change = """Amendment effective 2020-05-16
The first sentence of Section 2 is replaced as follows:
“The term runs for three months.”"""
    version = describe(build(orig, change))["changes"][0]["version"]["text"]
    assert "two months" not in version
    assert "Term and termination" in version and "Notices must be posted" in version


def test_unbounded_preamble_cannot_retire_the_body_of_an_unnumbered_letter():
    base = """This agreement takes effect on 2019-01-01.
The parties are considering a collaboration.
Records must be destroyed on request.
The parties will notify one another if access is compromised."""
    rev = """Amendment effective 2020-02-01
The preamble of the Agreement is replaced as follows:
“This agreement covers a product trial.”"""
    state = describe(build(base, rev))
    assert state["changes"][0]["status"] == "review"
    assert next(c for c in state["clauses"] if "destroyed" in c["text"])["status"] == "active"


def test_affirming_an_original_effective_date_does_not_date_the_amendment():
    rev = """This amendment confirms that the existing agreement (the “Original Agreement”) is effective as of January 1, 2017.
Section 5 is deleted."""
    assert edits(rev)["changes"][0]["status"] == "review"


@pytest.mark.parametrize("transition", [
    "In consideration of the premises the parties hereby agree as follows: 1.",
    "Both firms mutually agree to the following terms: 1.",
])
def test_preamble_stops_before_the_operative_transition(transition):
    orig = f"""This Agreement is effective on 2018-01-02.
The parties intend to test a new service.
{transition}
The pilot reports must be returned on request.
2. The recipient agrees to limit access."""
    amendment = """Amendment effective 2023-06-02
The preamble of the Agreement is replaced as follows:
“The parties intend to run two trials.”"""
    s = describe(build(orig, amendment))
    assert s["changes"][0]["status"] == "applied"
    assert next(c for c in s["clauses"] if "pilot reports" in c["text"])["status"] == "active"
    assert next(c for c in s["clauses"] if "new service" in c["text"])["status"] == "superseded"
