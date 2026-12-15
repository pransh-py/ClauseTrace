import base64
import io
import zipfile

import pytest

from clausetrace.agreements import InputError, describe, read_sources


def file(text, name="terms.txt", effective=None):
    data = text.encode() if isinstance(text, str) else text
    return dict(name=name, data=base64.b64encode(data).decode(), effective=effective)


NDA = """Confidentiality Agreement effective January 1, 2020
1. Confidential Information means forecasts or reports.
2.1 Return. All copies must be destroyed within thirty days of request.
3. Use. Recipients shall only evaluate the proposal."""
REV = """Amendment effective 2021-03-02
Section 2.1 is deleted and replaced in its entirety with the following:
All copies must be destroyed within sixty days of request."""
ADD = """Second amendment, effective May 4, 2022
Section 2.1 is amended by adding the following sentence:
Encrypted backup copies may be retained."""


def load(*more):
    return read_sources([file(NDA), *(file(t, f"{i}.txt") for i, t in enumerate(more))])


def test_timeline_out_of_order_with_exception():
    case = load(ADD, REV)
    for c in case.clauses:
        assert case.docs[c.doc].text[c.start : c.end] == c.text
    then = describe(case, "2020-12-01")
    now = describe(case, "2022-05-04")
    assert [c["kind"] for c in now["changes"]] == ["replaces", "adds"]
    assert all(c["status"] == "future" for c in then["changes"])
    assert all(c["status"] == "applied" for c in now["changes"])
    assert any(c["status"] == "superseded" and "thirty days" in c["text"] for c in now["clauses"])
    assert any(c["status"] == "active" and "sixty days" in c["text"] for c in now["clauses"])
    assert any(c["status"] == "active" and "backup" in c["text"] for c in now["clauses"])


@pytest.mark.parametrize(
    "change",
    [
        REV.replace("2.1", "42"),
        REV.replace(" effective 2021-03-02", ""),
        REV.replace("is deleted", "shall, upon closing, be deleted"),
        REV.replace("is deleted", "is not deleted"),
        REV.replace("2021-03-02", "2011-03-02"),
    ],
)
def test_never_guess_missing_target_date_or_condition(change):
    state = describe(load(change))
    assert state["warnings"]
    assert not any(c["status"] == "superseded" for c in state["clauses"])


def test_two_replacements_same_day_are_ambiguous():
    state = describe(load(REV, REV.replace("sixty", "ninety")))
    assert all(c["status"] == "review" for c in state["changes"])


def test_partial_update_keeps_original():
    change = 'Effective 2 April 2023\nSection 3 is amended by replacing "proposal" with "acquisition".'
    s = describe(load(change))
    assert s["changes"][0]["kind"] == "modifies"
    assert not any(c["status"] == "superseded" for c in s["clauses"])


def test_reader():
    blob = io.BytesIO()
    with zipfile.ZipFile(blob, "w") as z:
        z.writestr(
            "word/document.xml",
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Agreed. Return all drawings within four working days.</w:t></w:r></w:p></w:body></w:document>',
        )
    assert "four working" in read_sources([file(blob.getvalue(), "copy.docx")]).docs[0].text
    for bad in [
        [file("bad", "a.pdf")],
        [file(NDA), file(NDA)],
        [file("bad", "a.docx")],
        [file(NDA, "z.exe")],
    ]:
        with pytest.raises(InputError):
            read_sources(bad)


def test_last_signature_and_defined_term_are_separate_from_duration():
    first = file("""Mutual confidentiality agreement made on the last date signed below.
Article IV. Term. The term of this Agreement expires after 8 months.
Article V. Duties.
(a) During the 6-month period (the “Review Window”), no exports.
Date: Jan 1, 2020     Date: Jan 2, 2020""")
    second = file(
        """Amendment to the agreement effective January 2, 2020.
The parties extend the term of the Agreement through September 1, 2023 and amend the definition of “Review Window” to mean three months from April 5, 2023.
This amendment is effective on the last date signed below.
Date: Apr 1, 2023 | Date: Apr 3, 2023""",
        "change.txt",
    )
    result = describe(read_sources([first, second]))
    assert [d["effective"] for d in result["documents"]] == ["2020-01-02", "2023-04-03"]
    assert {ch["target"] for ch in result["changes"]} == {"iv", "v(a)"}
    assert all(ch["status"] == "applied" for ch in result["changes"])


def test_unrelated_agreement_date_and_future_are_withheld():
    bad = "Amendment effective May 7, 2024\nWHEREAS the parties entered into the NDA dated February 3, 2017.\nSection 3 is deleted."
    assert describe(load(bad))["changes"][0]["status"] == "review"
    assert not any(x["status"] == "active" for x in describe(load(), "2018-03-01")["clauses"])


def test_recital_authority_is_not_an_edit_and_subsequent_provisions_are_separate():
    amend = """Amendment entered into as of April 21, 2023, between the parties.
WHEREAS Section 3 permits any part to be amended in writing.
1. Section 2.1 shall be replaced as follows:
Records must be returned to their owner.
2. All other terms remain in force.
IN WITNESS WHEREOF signed as of the date first written above."""
    s = describe(load(amend))
    assert [(x["target"], x["status"]) for x in s["changes"]] == [("2.1", "applied")]
    assert not any("other terms" in c["text"] and c["status"] == "active" for c in s["clauses"])


def test_short_inline_and_multi_hop_replacements():
    first = "Effective July 1, 2020\nSection 3 is hereby replaced as follows: Internal use is allowed."
    second = "Effective July 2, 2020\nSection 3 is restated as follows: Internal use is prohibited."
    s = describe(load(second, first))
    assert [x["status"] for x in s["changes"]] == ["applied", "applied"]
    assert any("allowed" in c["text"] and c["status"] == "superseded" for c in s["clauses"])
    assert any("prohibited" in c["text"] and c["status"] == "active" for c in s["clauses"])


def test_review_dates_recompute_against_cached_graph():
    from clausetrace.agreements import instructions

    b = load(REV.replace(" effective 2021-03-02", ""))
    ops = instructions(b)
    b.docs[1].effective = "2025-02-11"
    b.docs[1].basis = "entered"
    assert describe(b, "2025-02-10", ops)["changes"][0]["status"] == "future"
    assert describe(b, "2025-02-11", ops)["changes"][0]["status"] == "applied"


def test_review_unknown_section_and_refuted_recital():
    case = load("""Effective January 1, 2022
WHEREAS Section 3 of the agreement permits the agreement to be amended in writing.
Section 2.1 is deleted in its entirety.""")
    out = describe(case)
    assert [c["kind"] for c in out["changes"]] == ["removes"]
    assert any("citation" in msg for msg in out["warnings"])
    assert any(c["section"] == "3" and c["status"] == "active" for c in out["clauses"])


def test_single_line_amendments_are_distinct():
    doc = "Confidentiality agreement effective 2022-01-01. Section 1. No resale. Section 2. No assignment."
    other = "Amendment effective 2023-01-01. Section 1 is replaced as follows: Resale is allowed. Section 2 is deleted."
    s = describe(read_sources([file(doc), file(other)]))
    assert [(ch["target"], ch["kind"], ch["status"]) for ch in s["changes"]] == [
        ("1", "replaces", "applied"),
        ("2", "removes", "applied"),
    ]


def test_verb_first_letter_sentences_and_missing_schedule():
    letter = """May 18, 2023
Amendment to the confidentiality agreement dated January 1, 2020
We amend and restate in its entirety the last sentence of Section 2.1 as follows:
“Transfer paper copies only.”
We agree to amend and restate in its entirety Section 3 as follows:
“3. [Reserved.]”
We amend the agreement by attaching hereto as Schedule B the additional terms.
Accepted as of the 18th day of May, 2023."""
    s = describe(load(letter))
    assert [(c["target"], c["kind"]) for c in s["changes"]] == [
        ("2.1", "modifies"),
        ("3", "replaces"),
        ("schedule b", "review"),
    ]
    assert s["documents"][1]["effective"] == "2023-05-18"
    assert any("Transfer paper" in c["text"] and c["status"] == "active" for c in s["clauses"])
    assert any("Schedule" in w or "attachment" in w for w in s["warnings"])


def test_accepts_binary_pdf_with_page_locations():
    import pypdf
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    writer = pypdf.PdfWriter()
    for text in [
        "Nondisclosure Agreement effective June 1, 2022",
        "Section 7. Do not copy source materials.",
    ]:
        page = writer.add_blank_page(width=600, height=800)
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 40 740 Td ({text}) Tj ET".encode())
        page[NameObject("/Contents")] = writer._add_object(stream)
        page[NameObject("/Resources")] = DictionaryObject(
            {
                NameObject("/Font"): DictionaryObject(
                    {
                        NameObject("/F1"): DictionaryObject(
                            {
                                NameObject("/Type"): NameObject("/Font"),
                                NameObject("/Subtype"): NameObject("/Type1"),
                                NameObject("/BaseFont"): NameObject("/Helvetica"),
                            }
                        )
                    }
                )
            }
        )
    buffer = io.BytesIO()
    writer.write(buffer)
    s = describe(read_sources([file(buffer.getvalue(), "example.pdf")]))
    assert [c["page"] for c in s["clauses"]] == [1, 2]


def test_multiline_partial_quote_is_kept_through_its_end():
    rev = """Amendment effective 2023-07-09
We restate the final sentence of Section 3 as follows:
“Authorized reviewers include employees assigned to this project and contractors that have completed due diligence and a separate agreement.
Notify the owner of each such agreement within seven days.”
Section 2.1 is deleted."""
    s = describe(load(rev))
    assert any(c["status"] == "active" and "seven days" in c["text"] for c in s["clauses"])


def test_explicit_substitution_creates_a_source_bound_comparison():
    amendment = """Effective 2023-09-01
Section 2.1 is amended by replacing “thirty days” with “fifteen days”."""
    s = describe(load(amendment))
    edit = s["changes"][0]
    assert edit["kind"] == "modifies"
    assert edit["substitution"] == {"before": "thirty days", "after": "fifteen days"}
    mismatch = describe(load(amendment.replace("thirty days", "six months")))
    assert mismatch["changes"][0]["status"] == "review"


def test_dates_on_change_matter_more_than_file_order():
    later = """Effective 2025-02-01
Section 3 is amended by replacing “investigation” with “evaluation”."""
    earlier = """Effective 2024-11-01
Section 3 is restated as follows: Use solely for investigation."""
    state = describe(load(later, earlier))
    assert [c["status"] for c in state["changes"]] == ["applied", "applied"]
    assert state["changes"][1]["previous"] == [state["changes"][0]["instruction"]]


def test_uncertain_new_wording_does_not_erase_existing_terms():
    b = load("""Effective June 4, 2025
We now permit a single archival copy of the drawings.""")
    state = describe(b)
    assert state["changes"][0]["status"] == "review"
    assert all(c["status"] == "active" for c in state["clauses"] if c["doc"] == 0)


@pytest.mark.asyncio
async def test_graph_readback_missing_relation_cannot_publish():
    from types import SimpleNamespace

    from clausetrace.contract_graph import ContractGraph, Extractor

    class MissingGraph:
        async def run_cypher(self, *args):
            return SimpleNamespace(rows=[])

    b = load(REV)
    extractor = Extractor(b)
    await extractor.extract(SimpleNamespace(text=extractor.text))
    reader = ContractGraph.__new__(ContractGraph)
    reader.graph = MissingGraph()
    reader.ids = {str(i): triple for i, triple in enumerate(extractor.expected)}
    reader.extractor = extractor
    with pytest.raises(RuntimeError, match="snapshot"):
        await reader.snapshot()


def test_access_review_only_selects_disclosure_evidence(monkeypatch):
    from collections import defaultdict

    from clausetrace.contract_reader import ContractReader

    reader = ContractReader.__new__(ContractReader)
    rows = [dict(id=k, path=[k]) for k in ("usage", "disclosure", "notice")]
    monkeypatch.setattr(reader, "rank", lambda q, s: (rows, defaultdict(list)))
    monkeypatch.setattr(reader, "_pick", lambda q, r: 1)
    state = dict(changes=[], disclosures=["disclosure"])
    assert reader.ask("May we share?", state, "request")["selected"] == "disclosure"
    assert reader.ask("May we share?", state, "question")["selected"] == "usage"
    state["disclosures"] = []
    assert reader.ask("May we share?", state, "request")["selected"] is None


def test_notification_of_breach_is_not_a_disclosure_permission(monkeypatch):
    from collections import defaultdict

    from clausetrace.contract_reader import ContractReader

    reader = ContractReader.__new__(ContractReader)
    rows = [
        dict(
            id="n",
            path=["n"],
            text="Promptly notify the recipient upon discovery of unauthorized disclosure.",
        ),
        dict(id="c", path=["c"], text="Disclose to an auditor only after obtaining written consent."),
    ]
    monkeypatch.setattr(reader, "rank", lambda q, s: (rows, defaultdict(list)))
    monkeypatch.setattr(reader, "_pick", lambda q, r: 1)
    state = dict(changes=[], disclosures=["n", "c"], notices=["n"])
    assert reader.ask("May I send this to the auditor?", state, "request")["selected"] == "c"
    state["disclosures"] = ["n"]
    assert reader.ask("May I send this to the auditor?", state, "request")["selected"] is None


def test_abstention_distinct_from_disclosure_retrieval(monkeypatch):
    from collections import defaultdict

    from clausetrace.contract_reader import ContractReader

    reader = ContractReader.__new__(ContractReader)
    rows = [dict(id="consent", path=["consent"])]
    monkeypatch.setattr(reader, "rank", lambda q, s: (rows, defaultdict(list)))
    monkeypatch.setattr(reader, "_pick", lambda q, r: 0)
    state = dict(changes=[], disclosures=["consent"])
    result = reader.ask("May I send this to a contractor?", state, "request")
    assert result["selection"] == "retrieval"
    assert result["selected"] == "consent"
    assert "verify manually" in result["label"]
    general = reader.ask("May I send this to a contractor?", state)
    assert general["selection"] == "abstained"
    assert general["selected"] is None


def test_letterhead_needs_signed_reference_and_stops_at_attachments():
    body = """Private and confidential
Juniper Cooperation, 4946 Long Industrial Boulevard, Denver
July 17, 2021
4. Each party must respond within six weeks following receipt.
Very truly yours,
Accepted and agreed as of the date first written above.
Exhibit B
Named persons and affiliations"""
    amendment = """The parties agree to this amendment made as of 2022-01-14.
WHEREAS this concerns the agreement dated July 17, 2021.
Section 4 is amended by replacing the phrase “six weeks” with the phrase “five days”.
This amendment was executed by its signatories as of the date set forth above."""
    b = read_sources([file(body), file(amendment, "addendum.txt")])
    assert b.docs[0].effective == "2021-07-17" and b.docs[0].basis == "effective"
    assert b.docs[1].effective == "2022-01-14" and b.docs[1].basis == "effective"
    assert describe(b, "2022-01-13")["changes"][0]["status"] == "future"
    state = describe(b, "2022-01-14")
    ch = state["changes"][0]
    assert ch["status"] == "applied"
    assert ch["substitution"] == {"before": "six weeks", "after": "five days"}
    assert len(ch["previous"]) == 1
    assert not any(c["section"] == "4" and "Named persons" in c["text"] for c in state["clauses"])
    for ambiguous in (body.split("Very truly")[0], body.replace("July 17", "July 18, 2021\nJuly 17")):
        assert read_sources([file(ambiguous)]).docs[0].basis != "effective"


def test_absent_wording_in_quoted_edit_blocks_application():
    replacement = """Amendment effective 2024-09-15
Section 3 is amended by replacing the phrase “invented words” with the phrase “a purpose”."""
    assert describe(load(replacement))["changes"][0]["status"] == "review"


def test_page_decoration_does_not_end_a_section():
    body = """Agreement effective March 4, 2024
5. No distribution.
- 4 -

CONFIDENTIAL

* * *
Distribution to in-house advisers is allowed under written terms.
Exhibit D
List of recipients"""
    c = read_sources([file(body)]).clauses
    assert next(p.section for p in c if "in-house" in p.text) == "5"
    assert next(p.section for p in c if "List of recipients" in p.text) == ""
