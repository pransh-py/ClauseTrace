"""Prove that the local checklist receives only the reconciled, dated wording."""

import pytest

from clausetrace.agreements import InputError, describe
from clausetrace.checklist import current_sources, locate, check_trace
from tests.test_agreements import load, REV, ADD

EDIT = """Amendment effective 2022-02-02
Section 2.1 is amended by replacing “thirty days” with “ninety days”."""


def test_cutoff_changes_wording_and_maps_all_three_partial_edit_fragments():
    bundle = load(EDIT)
    earlier, _ = current_sources(describe(bundle, "2022-02-01"))
    current, refs = current_sources(describe(bundle, "2022-02-02"))
    assert "thirty days" in earlier["text"] and "ninety" not in earlier["text"]
    assert "ninety days" in current["text"] and "thirty" not in current["text"]
    i = next(i for i, r in enumerate(refs) if "ninety days" in r["text"])
    cited = locate(refs, [i])[0]
    assert [s["file"] for s in cited["sources"]] == [1, 2, 1]
    for p in cited["sources"]:
        assert p["text"] == bundle.docs[p["file"] - 1].text[p["start"] : p["end"]]
    assert cited["changes"] == ["C6"]


def test_replacement_plus_addition_provenance():
    bundle = load(REV, ADD)
    doc, refs = current_sources(describe(bundle, "2025-05-01"))
    assert doc["text"].count("sixty days") == 1
    assert doc["text"].count("backup copies") == 1
    assert "thirty days" not in doc["text"] and "following:" not in doc["text"]
    assert all(doc["text"][a:b] == r["text"] for (a, b), r in zip(doc["spans"], refs, strict=True))
    assert any("C7" in [p["id"] for p in r["sources"]] and "C6" in r["changes"] for r in refs)


def test_no_automatic_verdict_for_disputed_edits_or_stale_ranges():
    with pytest.raises(InputError):
        current_sources(describe(load(EDIT.replace("thirty days", "one hour"))))
    state = describe(load(EDIT))
    state["changes"][0]["version"]["pieces"][1]["start"] -= 1
    with pytest.raises(InputError):
        current_sources(state)
    with pytest.raises(InputError):
        current_sources(describe(load(), "2009-01-01"))


def test_broken_graph_route_and_unretrieved_citation_rejected():
    record = dict(
        retrieved=[0],
        cited=[0],
        label="Entailment",
        source_tokens=2,
        error=None,
        path=[
            dict(span=0, via="HydraDB", edges=[dict(src="span:0", kind="REFERS_TO", dst="span:1")])
        ],
    )
    check_trace(record, 2)
    with pytest.raises(ValueError):
        check_trace(dict(record, cited=[1]), 2)
    record["path"][0]["edges"][0].update(src="span:2")
    with pytest.raises(ValueError):
        check_trace(record, 3)


def test_temporary_graph_released_if_worker_times_out(tmp_path, monkeypatch):
    from scripts import nda_checklist as app
    from subprocess import TimeoutExpired

    for name in ("scope.npz", "train.json", "key"):
        (tmp_path / name).touch()
    cleaned = []
    monkeypatch.setattr(app.volatile, "handle", lambda: "one-review")
    monkeypatch.setattr(app.volatile, "allocate", lambda name: ("bolt://127.0.0.1:16372", "dummy"))
    monkeypatch.setattr(app.volatile, "folder", lambda name: tmp_path)
    monkeypatch.setattr(app.volatile, "destroy", cleaned.append)

    def interrupted(cmd, **kwargs):
        assert kwargs["env"]["CT_GRAPH_PORT"] == "16372"
        assert kwargs["env"]["HF_HUB_OFFLINE"] == "1"
        assert "sensitive" not in str(cmd)
        raise TimeoutExpired(cmd, 1)

    monkeypatch.setattr(app.subprocess, "run", interrupted)
    with pytest.raises(TimeoutExpired):
        app.execute([{"data": "sensitive"}], None, tmp_path)
    assert cleaned == ["one-review"]


def test_cannot_use_persistent_benchmark_graph_for_an_upload(tmp_path, monkeypatch):
    import asyncio
    from clausetrace import config
    from clausetrace.checklist import review

    monkeypatch.setattr(config, "HOME", tmp_path)
    (tmp_path / "graph-token").write_text("public")
    with pytest.raises(InputError, match="temporary"):
        asyncio.run(review(load(), None, ("bolt://127.0.0.1:17694", "public"), tmp_path))
