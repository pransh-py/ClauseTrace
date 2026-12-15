
import pytest

from scripts.scorecard import page, write


def test_unscored_preview_discloses_the_protocol_without_publishing_estimates(tmp_path):
    dest=tmp_path/"web"/"index.html"
    write(tmp_path/"no-report", dest)
    body=dest.read_text()
    assert "No verified score" in body and "make eval" in body
    assert "2,091" in body and "Measured results" not in body
    assert "<script" not in body


def test_missing_or_malformed_artifacts_never_render_a_score(tmp_path):
    report=tmp_path.resolve()/"broken"
    report.mkdir()
    (report/"summary.json").write_text('{"placeholder":"NEVER SHOW"}')
    dest=tmp_path/"out.html"
    with pytest.raises(ValueError):
        write(report,dest)
    assert not dest.exists()


def test_ties_negative_results_reference_and_unpriced_hardware_are_visible():
    metrics=dict(questions=2091,correct=1200,accuracy=1200/2091,macro_f1=.42,
                 contradiction_recall=.01,complete_evidence_coverage=.86,
                 mean_latency_ms=231,p50_latency_ms=209,p95_latency_ms=466,
                 setup_elapsed_ms=2091,invalid_predictions=1,
                 fully_loaded_cost_per_question_usd=None)
    delta=dict(accuracy_difference=-.003,ci95=[-.011,.007],wins=10,losses=16,ties=2065)
    data=dict(arms={key:metrics for key in ("dense","graph","hybrid","train_majority")},
              comparisons={"graph-minus-"+k:delta for k in ("dense","hybrid")},
              context_audit=dict(graph_augmented=123,changed=78),manifest_sha256="a"*64,
              unexpected="NEVER INCLUDE THIS",run_id="private local directory")
    body=page(data)
    for term in ("−0.30 pp","includes zero","2,065 ties","10 wins","16 losses",
                 "unpriced","Training majority","Unknown","232.0 ms","Measured results","a"*64):
        assert term in body
    assert "NEVER INCLUDE THIS" not in body and "private local directory" not in body
    assert "winner" not in body.lower()


def test_incomplete_followup_does_not_publish_fallback_as_current(tmp_path):
    report=tmp_path/"original"
    evidence=tmp_path/"followup"
    evidence.mkdir()
    dest=tmp_path/"web"/"index.html"
    with pytest.raises(ValueError):
        write(report,dest,evidence)
    assert not dest.exists()


def test_upload_summary_is_separate_and_uses_the_recorded_manual_review():
    from scripts.scorecard import upload_results
    text=upload_results()
    for term in ("Free-form questions","13 of 30","5 wrong","1 wrong","10 for review"):
        assert term in text
    assert "ContractNLI" in text
