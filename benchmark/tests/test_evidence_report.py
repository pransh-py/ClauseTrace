import copy
import pytest

from scripts.evidence_report import summarize_paths, export_rows


def fixture():
    dense = dict(
        agreement_id="12",
        hypothesis_id="nda-33",
        arm="dense",
        correct=False,
        error=None,
        elapsed_ms=12.344,
        cost_usd=0.0,
        fully_loaded_cost_usd=0.0,
        label="NotMentioned",
        gold="Entailment",
        gold_evidence=[2],
        source_tokens=10,
        citation_valid=True,
        retrieved=[1],
        cited=[],
        evidence_complete=False,
        path=[dict(span=1, via="vector")],
    )
    plain = dict(dense, arm="hybrid")
    graph = dict(
        dense,
        arm="graph",
        label="Entailment",
        correct=True,
        cited=[2],
        retrieved=[2],
        evidence_complete=True,
        path=[
            dict(
                span=2,
                via="HydraDB",
                expanded=True,
                edges=[dict(src="span:2", kind="QUALIFIES", dst="span:1", id="example")],
            )
        ],
    )
    return [dense, plain, graph]


def test_counts_recovered_displaced_and_unanswered():
    rows = fixture()
    flip = copy.deepcopy(rows)
    for r in flip:
        r.update(
            agreement_id="13",
            gold="Contradiction",
            gold_evidence=[1],
            evidence_complete=1 in r["retrieved"],
            correct=False,
        )
    rows += flip
    audit = summarize_paths(rows)
    assert audit["changed"] == 2 and audit["expanded"] == 2
    assert audit["evidence_gained"] == audit["evidence_lost"] == 1
    assert audit["with_matching_citation"]["graph"] == 1
    assert audit["with_matching_citation"]["dense"] == 0
    assert audit["graph_augmented"] == 2 and audit["answer_changed"] == 2
    csv = export_rows(rows)
    assert len(csv.splitlines()) == 7
    assert not any(
        s in csv for s in ("Entailment", "example", "span:2", "NotMentioned", "Contradiction")
    )


def test_reject_unpaired_spoof_and_unsafe_ledger_values():
    rows = fixture()
    with pytest.raises(ValueError):
        summarize_paths(rows[:-1])
    with pytest.raises(ValueError):
        summarize_paths([*rows, rows[-1]])
    rows[-1]["path"][0]["span"] = 7
    with pytest.raises(ValueError):
        summarize_paths(rows)
    rows = fixture()
    rows[0]["agreement_id"] = "=2+2"
    with pytest.raises(ValueError):
        export_rows(rows)
