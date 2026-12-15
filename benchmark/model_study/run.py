"""An opt-in, full-development Qwen3 comparison using the original inference and scoring paths."""
from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timezone
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from benchmark.common import canonical, digest, file_hash, read_json, read_jsonl, write_json
from benchmark.run import predict
from benchmark.score import score_run
from .compare import compare
from .protocol import PLAN, SIZES, check_code, check_prepared, load_answerer, probe, weights


def predict_size(output, size):
    from clausetrace.engine import Encoder, Engine

    study = check_code()
    check_prepared(read_json(output / "prepared.json"))
    folder = weights(size)

    class StudyEngine(Engine):
        async def setup(self):
            self.encoder = Encoder()
            self.answerer = load_answerer(folder)

        def manifest(self):
            return {**super().manifest(), **PLAN[size], "study_sha256": study}

    asyncio.run(predict(output, StudyEngine))


def assert_paired_engines(root, lock):
    engines = []
    prepared = []
    for size in SIZES:
        folder = root / size
        meta = read_json(folder / "prepared.json")
        check_prepared(meta)
        prepared.append(meta)
        manifest = read_json(folder / "manifest.json")
        engine = manifest["engine"].copy()
        if (manifest["split"] != "dev" or engine["study_sha256"] != lock or
                any(engine.pop(k) != v for k, v in PLAN[size].items())):
            raise ValueError("Wrong inference configuration")
        engines.append(engine)
    if prepared[0] != prepared[1] or engines[0] != engines[1]:
        raise ValueError("A non-model input differs")


def seal(root):
    files = {size: file_hash(root / size / "predictions.seal.json") for size in SIZES}
    return {"runs": files, "registration": file_hash(root / "registration.json")}


def score(root, replay=False):
    study = check_code()
    reg = read_json(root / "registration.json")
    if (reg["study_sha256"] != study or reg["plan"] != PLAN or
            read_json(root / "paired.seal.json") != seal(root)):
        raise ValueError("Changed registration or prediction seals")
    assert_paired_engines(root, study)
    summaries, ledgers = {}, {}
    for size in SIZES:
        folder = root / size
        if replay:
            # Regenerate scored records from sealed inputs, never trust an edited scored ledger.
            with tempfile.TemporaryDirectory() as scratch:
                copy = Path(scratch)
                for name in ("manifest.json", "setup.json", "prepared.json", "predictions.seal.json",
                             "predictions.jsonl", "scoring", "inference"):
                    (copy / name).symlink_to((folder / name).resolve())
                result = score_run(copy)
                for name in ("summary.json", "scored.jsonl", "reference.jsonl", "measurements.json"):
                    if file_hash(copy / name) != file_hash(folder / name):
                        raise ValueError("Scored artifact changed: " + name)
                ledgers[size] = read_jsonl(copy / "scored.jsonl")
        else:
            result = score_run(folder)
            ledgers[size] = read_jsonl(folder / "scored.jsonl")
        summaries[size] = result
    report = {"study_sha256": study, "paired_seal_sha256": digest(seal(root)),
              "primary": PLAN["primary"], "split": "dev", "headline_eligible": False,
              "runs": summaries, **compare(ledgers["small"], ledgers["large"])}
    if replay:
        if canonical(report) != canonical(read_json(root / "comparison.json")):
            raise ValueError("Replay does not match saved comparison")
        print("Exact replay", file_hash(root / "comparison.json"))
    else:
        write_json(root / "comparison.json", report)
        print("Saved", root / "comparison.json")


def execute(root):
    lock = check_code()
    root.mkdir(parents=True, exist_ok=False)
    checks = {}
    for size in SIZES:
        child(root, "preflight", size)
        checks[size] = read_json(root / (size + "-probe.json"))
    if any(checks["small"][k] != checks["large"][k] for k in ("token_ids", "prompt")):
        raise ValueError("Mismatched synthetic probes")
    write_json(root / "registration.json", {
        "study_sha256": lock, "plan": PLAN, "probes": checks,
        "registered_utc": datetime.now(timezone.utc).isoformat()})
    print("Registered", lock, flush=True)
    subprocess.run([sys.executable, "-m", "benchmark.prepare", "--split", "dev",
                    "--output", str(root / "small")], check=True)
    check_prepared(read_json(root / "small" / "prepared.json"))
    shutil.copytree(root / "small", root / "large")
    for size in SIZES:
        print("Starting", PLAN[size]["model"], flush=True)
        child(root, "predict", size)
        print("Sealed", size, flush=True)
    assert_paired_engines(root, lock)
    write_json(root / "paired.seal.json", seal(root))
    child(root, "score")


def child(root, action, size=None):
    args = [sys.executable, "-m", "benchmark.model_study.run", action, str(root)]
    subprocess.run(args + ([size] if size else []), check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "replay", "preflight", "predict", "score"))
    parser.add_argument("output", type=Path)
    parser.add_argument("size", choices=SIZES, nargs="?")
    args = parser.parse_args()
    root = args.output.resolve()
    if (args.action in ("preflight", "predict")) != (args.size is not None):
        parser.error("Specify size only for preflight and predict")
    if args.action == "run":
        execute(root)
    elif args.action == "preflight":
        check_code()
        check = probe(load_answerer(weights(args.size, download=True)))
        write_json(root / (args.size + "-probe.json"), check)
    elif args.action == "predict":
        predict_size(root / args.size, args.size)
    else:
        score(root, replay=args.action == "replay")
