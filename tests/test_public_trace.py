from copy import deepcopy
import json
from pathlib import Path
import pytest

from scripts.review_trace import projection
from tests.test_review import edges


def test_replay_matches_public_trace_without_internal_identifiers(edges):
    found = projection(edges,{"purchaser"})
    assert found == projection(list(reversed(edges)), {"purchaser"})
    assert found == json.loads(Path("notebooks/public-review.json").read_text())
    assert "generation" not in json.dumps(found) and "synthetic-" not in json.dumps(found)
    assert {s["key"] for s in found["sources"]} == {"nda","sale","amendment","filing"}
    assert len(found["links"])==8
    assert found["closing"]["newly_ready"] == ["A01","A02"]
    assert found["withdrawal"]["lost"] == ["A02"]
    assert found["withdrawal"]["rows"][0]["change"] == "basis"
    assert found["withdrawal"]["rows"][0]["primary"] == ["nda-0"]
    assert found["withdrawal"]["rows"][3]["change"] == "unchanged"
    assert found["withdrawal"]["rows"][-1]["group"] == "history"


def test_refuse_bad_walk_or_unverified_source(edges):
    with pytest.raises(ValueError):
        projection(edges,{"lender"})
    altered=deepcopy(edges)
    next(e for e in altered if e["source"]=="amendment")["end"]-=1
    with pytest.raises(ValueError):
        projection(altered,{"purchaser"})
