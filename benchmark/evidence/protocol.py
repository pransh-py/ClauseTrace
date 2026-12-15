"""A second registration that leaves the original harness and lock intact."""

from pathlib import Path
import sys

from benchmark.common import file_hash, read_json, write_json
from benchmark.prepare import PINS_PATH
from scripts.freeze import LOCK as LEGACY, fingerprint as original_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LOCK = HERE / "protocol.lock.json"
PLAN = read_json(HERE / "plan.json")


def fingerprint():
    if file_hash(LEGACY) != PLAN["legacy_protocol"] or original_files() != read_json(LEGACY):
        raise ValueError("The original official benchmark changed")
    files = [
        LEGACY,
        HERE / "plan.json",
        *HERE.glob("*.py"),
        *(ROOT / "clausetrace").glob("scope_*.py"),
    ]
    return {p.relative_to(ROOT).as_posix(): file_hash(p) for p in sorted(files)}


def check_code():
    if fingerprint() != read_json(LOCK):
        raise ValueError("Evidence experiment drift")
    return file_hash(LOCK)


def validate_preparation(meta):
    pins = read_json(PINS_PATH)
    split = meta["split"]
    if split not in ("dev", "test"):
        raise ValueError("Expected full dev or test split")
    expected = pins["splits"][split]
    n = expected["documents"]
    if (
        meta.get("limit_docs") is not None
        or meta.get("documents") != n
        or meta.get("hypotheses") != 17
        or meta.get("expected_questions") != n * 17
        or meta.get("headline_eligible") != (split == "test")
        or meta.get("dataset_revision") != pins["revision"]
    ):
        raise ValueError("Partial or different benchmark")
    for s in ("train", split):
        if meta["inputs"][s]["git_blob_sha1"] != pins["splits"][s]["git_blob_sha1"]:
            raise ValueError("Input mismatch")


if __name__ == "__main__":
    if sys.argv[1:] == ["--register"] and not LOCK.exists():
        write_json(LOCK, fingerprint())
    elif sys.argv[1:]:
        raise SystemExit("This revision is already registered or the flag is invalid")
    print("Evidence protocol", check_code())
