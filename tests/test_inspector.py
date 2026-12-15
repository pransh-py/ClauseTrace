import pytest

from scripts.inspector import build_model, html_bundle


def record(arm, **extra):
    return dict(agreement_id="12",hypothesis_id="h1",arm=arm,label="Entailment",correct=True,
                gold="Entailment",gold_evidence=[0],source_tokens=5,cited=[0],retrieved=[0],
                path=[{"via":"HydraDB","span":0,"edges":[{"src":"span:0","dst":"topic:duty","kind":"MENTIONS"}]}],
                elapsed_ms=11.4, fully_loaded_cost_usd=0.0, error=None, **extra)


def dataset():
    return {"documents":[{"id":"12","text":"🐋 </script><img src=x>","spans":[[0,22]]}],
            "questions":{"h1":"What does it say?"}}


def test_viewer_has_one_comparison_per_triple_and_preserves_offsets():
    model=build_model(dataset(),[record(arm) for arm in ("dense","hybrid","graph")])
    assert model["docs"]["12"][0][2]=="🐋 </script><img src=x>"
    assert len(model["cases"])==1
    assert set(model["cases"][0]["arms"])=={"graph","hybrid","dense"}
    page=html_bundle(model,"dev","sample")
    assert "</script><img" not in page and "What does it say?" in page


def test_incomplete_triples_and_duplicate_rows_are_rejected():
    with pytest.raises(ValueError):
        build_model(dataset(),[record("graph")])
    with pytest.raises(ValueError):
        build_model(dataset(),[record("graph"),record("graph"),record("hybrid"),record("dense")])
