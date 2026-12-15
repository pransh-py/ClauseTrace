"""Exercise release validation using only disposable, synthetic artifacts."""
import hashlib
import json
from pathlib import Path
from types import ModuleType

import pytest


EXPORTED_PAYLOADS = (
    "README.md", "questions.csv", "summary.json", "manifest.json",
    "predictions.seal.json", "workflow.json",
)
PROTECTED_RUN_FILES = (
    "manifest.json", "prepared.json", "inference/dataset.json", "setup.json",
    "predictions.jsonl",
)


def write_json(path, value):
    path.write_text(json.dumps(value, sort_keys=True) + "\n", encoding="utf-8")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def refresh_checksums(report):
    write_json(report / "checksums.json", {
        name: sha256(report / name) for name in EXPORTED_PAYLOADS
    })


@pytest.fixture
def release(tmp_path, monkeypatch):
    # Execute the one permitted source file directly, avoiding project imports
    # and bytecode writes. All subsequent package reads resolve under tmp_path.
    source = Path(__file__).resolve().parents[1] / "scripts/package.py"
    package = ModuleType("isolated_package_under_test")
    package.__file__ = str(source)
    exec(compile(source.read_text(encoding="utf-8"), str(source), "exec"), package.__dict__)
    root = tmp_path.resolve()
    monkeypatch.setattr(package, "ROOT", root)
    (root / "README.md").write_text("Synthetic source distribution.\n", encoding="utf-8")
    report = root / "benchmark/official"
    report.mkdir(parents=True)
    run_id = "synthetic-official-run"
    write_json(report / "manifest.json", {
        "schema_version": 1, "run_id": run_id, "split": "test",
    })
    manifest_hash = sha256(report / "manifest.json")
    write_json(report / "predictions.seal.json", {
        "run_id": run_id,
        "files": {
            name: manifest_hash if name == "manifest.json" else "a" * 64
            for name in PROTECTED_RUN_FILES
        },
    })
    write_json(report / "summary.json", {
        "schema_version": 1, "run_id": run_id, "split": "test",
        "headline_eligible": True, "prediction_rows": 6273,
        "reference_rows": 2091, "manifest_sha256": manifest_hash,
        "arms": {arm: {"questions": 2091} for arm in (
            "dense", "hybrid", "graph", "train_majority"
        )},
    })
    (report / "README.md").write_text("Synthetic official report.\n", encoding="utf-8")
    (report / "questions.csv").write_text(
        "agreement_id,hypothesis_id,arm,correct\n" + "".join(
            f"synthetic-{document},synthetic-{hypothesis},{arm},False\n"
            for document in range(123) for hypothesis in range(17)
            for arm in ("dense", "hybrid", "graph")
        ), encoding="utf-8",
    )
    write_json(report / "workflow.json", {"synthetic": True})
    refresh_checksums(report)
    return package, root, report


def test_complete_synthetic_official_report_is_included(release):
    package, _, _ = release
    names = dict(package.entries(include_report=True))
    assert {"benchmark/official/" + name for name in (
        *EXPORTED_PAYLOADS, "checksums.json"
    )} <= names.keys()


def test_source_package_excludes_runtime_and_official_report(release):
    package, root, _ = release
    runtime = root / ".runtime"
    runtime.mkdir()
    (runtime / "private.json").write_text("synthetic private marker", encoding="utf-8")
    assert set(dict(package.entries())) == {"README.md"}


def test_changed_checksummed_artifact_is_rejected(release):
    package, _, report = release
    (report / "README.md").write_text("Changed after export.\n", encoding="utf-8")
    with pytest.raises(ValueError):
        list(package.entries(include_report=True))


@pytest.mark.parametrize("missing", (*EXPORTED_PAYLOADS, "checksums.json"))
def test_missing_required_official_artifact_is_rejected(release, missing):
    package, _, report = release
    (report / missing).unlink()
    with pytest.raises((ValueError, OSError)):
        list(package.entries(include_report=True))


@pytest.mark.parametrize("omitted", (None, *EXPORTED_PAYLOADS))
def test_incomplete_checksum_inventory_is_rejected(release, omitted):
    package, _, report = release
    checksums = read_json(report / "checksums.json")
    if omitted is None:
        checksums.clear()
    else:
        del checksums[omitted]
        # Omission must not turn an altered artifact into an unchecked payload.
        if omitted in ("README.md", "questions.csv"):
            with (report / omitted).open("a", encoding="utf-8") as stream:
                stream.write("synthetic unchecked addition\n")
    write_json(report / "checksums.json", checksums)
    with pytest.raises(ValueError):
        list(package.entries(include_report=True))


@pytest.mark.parametrize("mismatch", (
    "summary_run_id", "summary_manifest_hash", "seal_run_id", "seal_manifest_hash",
    "manifest_split",
))
def test_release_artifacts_must_belong_to_one_official_run(release, mismatch):
    package, _, report = release
    summary = read_json(report / "summary.json")
    manifest = read_json(report / "manifest.json")
    seal = read_json(report / "predictions.seal.json")
    if mismatch == "summary_run_id":
        summary["run_id"] = "another-synthetic-run"
    elif mismatch == "summary_manifest_hash":
        summary["manifest_sha256"] = "b" * 64
    elif mismatch == "seal_run_id":
        seal["run_id"] = "another-synthetic-run"
    elif mismatch == "seal_manifest_hash":
        seal["files"]["manifest.json"] = "b" * 64
    else:
        manifest["split"] = "dev"
        write_json(report / "manifest.json", manifest)
        # Preserve the hash links so this isolates the split identity check.
        summary["manifest_sha256"] = sha256(report / "manifest.json")
        seal["files"]["manifest.json"] = summary["manifest_sha256"]
    write_json(report / "summary.json", summary)
    write_json(report / "predictions.seal.json", seal)
    refresh_checksums(report)
    with pytest.raises(ValueError):
        list(package.entries(include_report=True))

def test_matching_size_csv_cannot_replace_a_missing_row_with_a_duplicate(release):
    package, _, report = release
    path=report/"questions.csv"
    lines=path.read_text().splitlines()
    lines[2]=lines[1]
    path.write_text("\n".join(lines)+"\n")
    refresh_checksums(report)
    with pytest.raises(ValueError,match="Duplicate"):
        list(package.entries(include_report=True))


def test_invalid_bundle_never_truncates_previous_release(release):
    package, root, report = release
    target=root/"previous.zip"
    target.write_bytes(b"existing verified release")
    (report/"README.md").write_text("changed")
    with pytest.raises(ValueError):
        package.build(target,True)
    assert target.read_bytes()==b"existing verified release"

def test_stage_refuses_incomplete_run_before_accessing_scores(tmp_path):
    from scripts.stage import stage
    with pytest.raises(ValueError,match="Unsealed"):
        stage(tmp_path,tmp_path/"publish")
    assert not (tmp_path/"publish").exists()


def test_stage_rejects_diagnostic_split(tmp_path):
    from scripts.stage import stage
    write_json(tmp_path/"predictions.seal.json",{})
    write_json(tmp_path/"summary.json",{"split":"dev"})
    with pytest.raises(ValueError,match="complete test"):
        stage(tmp_path,tmp_path/"publish")
    assert not (tmp_path/"publish").exists()


def test_partial_model_study_cannot_ship_as_a_result(release):
    package, root, _ = release
    path = root / "benchmark/model_study/observed"
    path.mkdir(parents=True)
    (path / "comparison.json").write_text("{}")
    with pytest.raises(ValueError, match="study"):
        list(package.entries(include_report=True))
    assert "benchmark/model_study/observed/comparison.json" not in dict(package.entries())
