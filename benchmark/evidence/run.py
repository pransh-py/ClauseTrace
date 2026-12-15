"""Run the second registered study in fresh, isolated processes and directories."""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

from benchmark.common import file_hash, read_json, write_json
from benchmark.run import predict, replay
from .protocol import check_code, validate_preparation, LOCK, PLAN
from .train import check_model
from clausetrace.scope_engine import ScopeEngine


class RegisteredEngine(ScopeEngine):
    def manifest(self):
        return {**super().manifest(), "protocol_sha256": check_code()}


def verify_registration(output):
    receipt = read_json(output / "registration.json")
    if receipt["protocol_sha256"] != check_code() or receipt["plan"] != PLAN:
        raise ValueError("Registration mismatch")
    meta = read_json(output / "prepared.json")
    validate_preparation(meta)
    if meta["split"] != receipt["split"]:
        raise ValueError("Different split")
    return receipt


def predict_only(output, model):
    receipt = verify_registration(output)
    if check_model(model, check_code())["sha256"] != receipt["checkpoint_sha256"]:
        raise ValueError("Fitted model changed before prediction")
    manifest = asyncio.run(predict(output, lambda scratch: RegisteredEngine(scratch, model)))
    if (
        check_code() != receipt["protocol_sha256"]
        or file_hash(model) != receipt["checkpoint_sha256"]
    ):
        raise ValueError("Experiment changed during inference")
    if manifest["engine"].get("checkpoint_sha256") != receipt["checkpoint_sha256"]:
        raise ValueError("Incorrect inference model, retain unscored attempts for inspection")


def run(output, model, split):
    protocol = check_code()
    fitted = check_model(model, protocol)
    output.mkdir(parents=True, exist_ok=False)
    write_json(
        output / "registration.json",
        dict(
            registered=datetime.now(timezone.utc).isoformat(),
            plan=PLAN,
            split=split,
            protocol_sha256=protocol,
            checkpoint_sha256=fitted["sha256"],
            training=fitted,
        ),
    )
    print("Registered", split, "protocol", protocol, "checkpoint", fitted["sha256"], flush=True)

    # Parent, trusted preparation, prediction and scorer do not share model state.
    def stage(module, *args):
        subprocess.run([sys.executable, "-m", module, "--output", str(output), *args], check=True)

    stage("benchmark.prepare", "--split", split)
    verify_registration(output)
    print("Prepared", split, "using the pinned files", flush=True)
    stage("benchmark.evidence.run", "--predict-only", "--model", str(model))
    check_code()
    print("Predictions sealed", file_hash(output / "predictions.seal.json"), flush=True)
    stage("benchmark.score")
    # The base scorer records its v1 command. Identify this invocation explicitly.
    measurements = read_json(output / "measurements.json")
    measurements.update(
        command="make eval" if split == "test" else "make evidence-dev",
        protocol_sha256=protocol,
        checkpoint_sha256=fitted["sha256"],
    )
    write_json(output / "measurements.json", measurements)
    seal = {
        name: file_hash(output / name)
        for name in (
            "registration.json",
            "predictions.seal.json",
            "scored.jsonl",
            "reference.jsonl",
            "summary.json",
            "measurements.json",
        )
    }
    write_json(output / "evidence.seal.json", seal)
    return read_json(output / "summary.json")


def audit(output):
    receipt = verify_registration(output)
    seal = read_json(output / "evidence.seal.json")
    names = {
        "registration.json",
        "predictions.seal.json",
        "scored.jsonl",
        "reference.jsonl",
        "summary.json",
        "measurements.json",
    }
    if seal != {name: file_hash(output / name) for name in names}:
        raise ValueError("Final study files changed")
    m = read_json(output / "manifest.json")["engine"]
    if (
        m["checkpoint_sha256"] != receipt["checkpoint_sha256"]
        or m["protocol_sha256"] != file_hash(LOCK)
        or receipt["training"]["sha256"] != m["checkpoint_sha256"]
        or receipt["training"]["recipe_sha256"] != file_hash(LOCK)
    ):
        raise ValueError("Inference does not match registration")
    return replay(output)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--model", type=Path)
    opt = p.add_mutually_exclusive_group(required=True)
    opt.add_argument("--split", choices=("dev", "test"))
    opt.add_argument("--predict-only", action="store_true")
    opt.add_argument("--audit", action="store_true")
    args = p.parse_args()
    output = args.output.resolve()
    if args.audit:
        result = audit(output)
    else:
        if not args.model:
            p.error("Pass the verified model path")
        if args.predict_only:
            predict_only(output, args.model.resolve())
            return
        result = run(output, args.model.resolve(), args.split)
    print(
        json.dumps(
            {
                k: result[k]
                for k in ("split", "run_id", "comparisons", "official_accuracy_gain_observed")
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
