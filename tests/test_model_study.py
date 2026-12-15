"""The follow-up study must never turn into a second official run."""
import copy

import pytest

from benchmark.common import ARMS
from benchmark.model_study.protocol import check_prepared, check_config, PLAN
from benchmark.model_study.compare import compare, paired_rows


def test_reject_test_or_partial_dev_even_when_dimensions_look_right():
    check_prepared(PLAN["input"])
    for change in ({"split": "test"}, {"limit_docs": 61}, {"headline_eligible": True},
                   {"expected_questions": 17}, {"gold_digest": "modified"}):
        with pytest.raises(ValueError):
            check_prepared({**PLAN["input"], **change})


def test_frozen_decoder_requires_tied_head_and_same_precision():
    config = {"model_type": "qwen3", "tie_word_embeddings": True,
              "quantization": {"bits": 4, "group_size": 64}}
    check_config(config)
    for change in ({"model_type": "other"}, {"tie_word_embeddings": False},
                   {"quantization": {"bits": 8, "group_size": 64}}):
        with pytest.raises(ValueError):
            check_config({**config, **change})


def fake():
    rows = []
    for did in ("first", "second"):
        for arm in ARMS:
            retrieved = [1, 2] if (arm == "graph") == (did == "first") else [1]
            rows.append(dict(agreement_id=did, hypothesis_id="statement", arm=arm,
                             retrieved=retrieved, source_tokens=len(retrieved),
                             retrieved_offsets=[[i, i+1] for i in retrieved],
                             attempts=[dict(prompt_sha256="a"*64, input_tokens=200)],
                             gold="Entailment", gold_evidence=[2], error=None,
                             label="NotMentioned", cited=[], correct=False,
                             evidence_complete=2 in retrieved))
    return rows


def test_paired_conversion_uses_both_direction_changes_and_the_same_documents():
    small, large = fake(), fake()
    for row in large:
        if row["arm"] == "graph" and row["agreement_id"] == "first":
            row.update(label="Entailment", correct=True, cited=[2])
    report = compare(small, list(reversed(large)))
    comparison = report["against"]["dense"]
    assert comparison["interaction"]["accuracy_difference"] == 0.5
    assert comparison["interaction"]["ci95"] == [0, 1]
    assert comparison["evidence"]["recovered"]["large"]["graph_correct"] == 1
    assert comparison["evidence"]["displaced"]["questions"] == 1
    assert report["upgrade"]["graph"]["wins"] == 1
    # A uniform model improvement cannot establish any graph interaction.
    for row in large:
        row.update(correct=True, label="Entailment", cited=[1])
    assert compare(small, large)["against"]["dense"]["interaction"]["ci95"] == [0, 0]


def test_absent_evidence_never_counts_as_complete():
    rows = fake()
    for row in rows:
        row.update(gold_evidence=[], evidence_complete=True)
    report = compare(rows, rows)["against"]["dense"]["evidence"]
    assert report["unannotated"]["questions"] == 2
    assert report["both"]["questions"] == 0


@pytest.mark.parametrize("problem", ["duplicate", "missing", "prompt", "order", "gold", "attempt"])
def test_changed_or_incomplete_pairs_cannot_support_a_claim(problem):
    a = fake()
    b = copy.deepcopy(a)
    if problem == "duplicate":
        b.append(b[0])
    if problem == "missing":
        b.pop()
    if problem == "prompt":
        b[0]["attempts"][0]["prompt_sha256"] = "b"*64
    if problem == "order":
        b[2]["retrieved"].reverse()
    if problem == "gold":
        b[0]["gold"] = "Contradiction"
    if problem == "attempt":
        b[0]["attempts"] = []
    with pytest.raises(ValueError):
        paired_rows(a, b)


def test_public_study_record_excludes_gold_prompts_text_and_paths():
    from scripts.model_report import public_pair
    left = fake()[0]
    left.update(elapsed_ms=123.0, fully_loaded_cost_usd=0, path="hidden", text="private",
                cost_usd=0, citation_valid=True)
    right = dict(left, correct=True, elapsed_ms=456.0)
    record = public_pair(left, right)
    assert record["small_correct"] is False and record["large_correct"] is True
    assert record["small_ms"] == 123 and record["large_ms"] == 456
    assert set(record).isdisjoint({"gold", "gold_evidence", "text", "path", "attempts",
                                   "label", "retrieved", "cited"})
    assert all(word not in str(record) for word in ("hidden", "private", "Entailment", "NotMentioned"))


def test_export_requires_matching_inputs(tmp_path):
    from scripts.model_report import export
    with pytest.raises((ValueError, FileNotFoundError)):
        export(tmp_path, tmp_path / "public")
    assert not (tmp_path / "public").exists()


def test_study_lock_and_original_are_both_enforced(tmp_path, monkeypatch):
    from benchmark.model_study import protocol
    assert len(protocol.check_code()) == 64
    (tmp_path / "study.lock.json").write_text("{}")
    (tmp_path / "plan.json").write_text("{}")
    monkeypatch.setattr(protocol, "HERE", tmp_path)
    with pytest.raises(ValueError, match="Study drift"):
        protocol.check_code()


def test_posthoc_error_breakdown_keeps_unresolved_and_invalid_separate():
    from scripts.model_report import contradiction_counts
    rows = [dict(gold="Contradiction", gold_evidence=[0], label=label, evidence_complete=True)
            for label in ["Entailment", "NotMentioned", "Contradiction", None]]
    rows += [dict(rows[0],gold="Entailment"), dict(rows[2],evidence_complete=False),
             dict(rows[1],gold_evidence=[])]
    assert contradiction_counts(rows) == (4, 1, 1, 1, 1)
