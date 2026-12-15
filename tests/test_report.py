from scripts.report import comparison_text, audit_row


def test_comparison_reports_ties_and_uncertainty():
    row = dict(accuracy_difference=-.01, ci95=[-.03,.015], wins=10, losses=11, ties=20)
    text = comparison_text("dense", row)
    assert "−1.00 pp" in text and "10 wins" in text and "11 losses" in text and "20 ties" in text
    assert "includes zero" in text


def test_audit_is_content_free_and_prices_unknown_charges_honestly():
    data = dict(agreement_id="3", hypothesis_id="nda-2", correct=False, evidence_complete=False,
                gold_evidence=[9], cited=[], retrieved=[1,2], path=[{"via":"HydraDB","span":1,
                "edges":[{"kind":"DEFINED_BY", "src":"secret"}]}], error="sensitive prompt",
                arm="graph", elapsed_ms=101.1, fully_loaded_cost_usd=None, cost_usd=None,
                label=None, source_tokens=200, citation_valid=False, attempts=[], gold="hidden")
    safe = audit_row(data)
    assert safe["failed"] and safe["graph_spans"] == 1 and safe["relations"] == "DEFINED_BY"
    assert safe["fully_loaded_cost_usd"] is None
    assert not any(x in str(safe) for x in ["hidden", "secret", "sensitive"])
