"""Run an isolated, pinned ContractNLI comparison or replay saved arithmetic."""
from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timezone
import hashlib
import math
import os
from pathlib import Path
import platform
import random
import subprocess
import sys
import time
import uuid

from .common import (ARMS, BOOTSTRAP_DRAWS, LABELS, SEED, SOURCE_TOKEN_CAP,
                     canonical, digest, file_hash, number, read_json, write_json)

QUESTION_TIMEOUT_SECONDS = 300


def redacted(value):
    """Keep configured credential values out of an offline provider error."""
    secrets = [v for k, v in os.environ.items()
               if len(v) >= 8 and any(s in k.upper() for s in ("API_KEY", "TOKEN", "PASSWORD", "SECRET"))]
    if isinstance(value, str):
        for secret in secrets:
            value = value.replace(secret, "[REDACTED]")
        return value
    if isinstance(value, list):
        return [redacted(v) for v in value]
    if isinstance(value, dict):
        return {k: redacted(v) for k, v in value.items()}
    return value


def failure(reason: str) -> dict:
    return {"label": None, "retrieved": [], "cited": [], "path": [], "source_tokens": 0,
            "cost_usd": None, "attempts": [], "error": reason,
            "citation_valid": False, "accounting_complete": False,
            "accounting_issues": ["No reliable usage returned"], "timeout": "Timeout" in reason}


def validate_output(raw: dict, span_count: int) -> dict:
    if not isinstance(raw, dict):
        return failure("Malformed engine output: expected object")
    try:
        canonical(raw)
    except (ValueError, TypeError):
        return failure("Malformed engine output: not finite JSON")
    errors, accounting_issues = [], []
    label = raw.get("label")
    if label not in LABELS:
        errors.append("invalid label")
    retrieved, cited = raw.get("retrieved"), raw.get("cited")
    valid_ids = lambda ids: (isinstance(ids, list) and
                             all(type(x) is int and 0 <= x < span_count for x in ids) and
                             len(ids) == len(set(ids)))
    if not valid_ids(retrieved):
        errors.append("invalid retrieved span IDs")
        retrieved = []
    citation_valid = valid_ids(cited) and set(cited or []).issubset(set(retrieved))
    if label in ("Entailment", "Contradiction") and not cited:
        citation_valid = False
    if not citation_valid:
        errors.append("invalid or missing citation")
        cited = cited if valid_ids(cited) else []
    tokens = raw.get("source_tokens")
    if type(tokens) is not int or not 0 <= tokens <= SOURCE_TOKEN_CAP:
        errors.append("source token cap violation")
        tokens = None
    if raw.get("error") is not None:
        errors.append("engine error: " + str(raw["error"]))
    if "path" not in raw:
        errors.append("missing evidence path")
    cost = raw.get("cost_usd")
    if not number(cost):
        cost = None
        accounting_issues.append("unknown question charge")
    attempts = raw.get("attempts")
    if not isinstance(attempts, list) or any(not isinstance(a, dict) for a in attempts):
        attempts = []
        accounting_issues.append("missing attempt ledger")
    if any(not number(a.get("cost_usd")) for a in attempts):
        accounting_issues.append("unknown attempt charge")
    elif cost is not None and not math.isclose(sum(a["cost_usd"] for a in attempts), cost,
                                             abs_tol=1e-10, rel_tol=1e-7):
        accounting_issues.append("attempt charges do not reconcile")
    return redacted({"label": None if errors else label, "retrieved": retrieved, "cited": cited,
                     "path": raw.get("path", []), "source_tokens": tokens, "cost_usd": cost,
                     "attempts": attempts, "error": "; ".join(errors) if errors else None,
                     "citation_valid": bool(citation_valid),
                     "accounting_complete": not accounting_issues,
                     "accounting_issues": accounting_issues,
                     "timeout": bool(raw.get("timeout")) or "timeout" in str(raw.get("error", "")).lower()})


def code_fingerprint() -> dict:
    return {p.name: file_hash(p) for p in sorted(Path(__file__).parent.glob("*.py"))}


async def predict(output: Path, engine_factory=None) -> dict:
    """This stage reads only sanitized documents/questions, never gold or majority."""
    prepared = read_json(output / "prepared.json")
    sanitized = read_json(output / "inference/dataset.json")
    if digest(sanitized) != prepared["sanitized_digest"]:
        raise ValueError("Sanitized input hash mismatch")
    documents, questions = sanitized["documents"], sanitized["questions"]
    if any(set(d) != {"id", "text", "spans"} for d in documents):
        raise ValueError("Forbidden engine input fields")
    if engine_factory is None:
        # Deliberately lazy: unit tests and replay require no engine, models or providers.
        from clausetrace.engine import Engine
        engine_factory = Engine
    workspace = output / "inference/engine"
    workspace.mkdir(parents=True, exist_ok=False)
    engine = engine_factory(workspace)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:12]
    setup_rows, errors = [], []
    engine_setup_start = time.perf_counter_ns()
    setup_error = None
    try:
        await engine.setup()
    except Exception as exc:
        setup_error = "setup_failed:" + type(exc).__name__
        errors.append(setup_error)
    shared_setup_ms = (time.perf_counter_ns() - engine_setup_start) / 1e6
    try:
        engine_manifest = redacted(engine.manifest())
        if not isinstance(engine_manifest, dict) or not engine_manifest:
            raise ValueError("Engine manifest must be a nonempty JSON object")
        canonical(engine_manifest)
    except Exception:
        await engine.close()
        raise
    manifest = {"schema_version": 1, "run_id": run_id, "split": prepared["split"],
                "engine": engine_manifest, "python": platform.python_version(),
                "platform": platform.platform(), "code_sha256": code_fingerprint(),
                "prepared_sha256": file_hash(output / "prepared.json"),
                "source_token_cap": SOURCE_TOKEN_CAP, "seed": SEED,
                "bootstrap_draws": BOOTSTRAP_DRAWS, "concurrency": 1,
                "question_timeout_seconds": QUESTION_TIMEOUT_SECONDS,
                "primary_comparison": "graph-minus-dense",
                "cost_basis": "Reported metered USD; local compute is timed but unpriced",
                "setup_error": setup_error}
    write_json(output / "manifest.json", manifest)
    rng = random.Random(SEED)
    physical_index_ms = 0.0
    try:
        with (output / "predictions.jsonl").open("x", encoding="utf-8") as stream:
            for doc in documents:
                did = doc["id"]
                index_start = time.perf_counter_ns()
                index_error = setup_error
                measurement = {}
                if not index_error:
                    try:
                        # index() cannot see hypotheses or annotations.
                        measurement = await engine.index(doc)
                        if not isinstance(measurement, dict):
                            raise ValueError("Malformed index measurement")
                    except Exception as exc:
                        index_error = "index_failed:" + type(exc).__name__
                index_elapsed_ms = (time.perf_counter_ns() - index_start) / 1e6
                physical_index_ms += index_elapsed_ms
                for arm in ARMS:
                    entry = measurement.get(arm, {})
                    good = isinstance(entry, dict) and number(entry.get("cost_usd")) and number(entry.get("elapsed_ms"))
                    setup_rows.append({"agreement_id": did, "arm": arm,
                                       "cost_usd": entry["cost_usd"] if good else None,
                                       "elapsed_ms": entry["elapsed_ms"] if good else index_elapsed_ms,
                                       "accounting_complete": good, "error": index_error})
                for hid in sorted(questions):
                    offset = rng.randrange(len(ARMS))
                    order = ARMS[offset:] + ARMS[:offset]
                    for arm in order:
                        started = time.perf_counter_ns()
                        if index_error:
                            result = failure(index_error)
                        else:
                            try:
                                raw = await asyncio.wait_for(engine.ask(did, questions[hid], arm),
                                                             timeout=QUESTION_TIMEOUT_SECONDS)
                                result = validate_output(raw, len(doc["spans"]))
                            except Exception as exc:
                                # A provider exception can contain credentials or request bodies.
                                result = failure("ask_failed:" + type(exc).__name__)
                        ended = time.perf_counter_ns()
                        row = {"run_id": run_id, "split": prepared["split"], "agreement_id": did,
                               "hypothesis_id": hid, "arm": arm, **result,
                               "elapsed_ms": (ended - started) / 1e6,
                               "started_monotonic_ns": started, "ended_monotonic_ns": ended,
                               "comparability_digest": digest({"engine": engine_manifest,
                                                                "document": prepared["document_digests"][did],
                                                                "hypothesis": questions[hid],
                                                                "source_token_cap": SOURCE_TOKEN_CAP}),
                               "retrieved_offsets": [doc["spans"][i] for i in result["retrieved"]]}
                        stream.write(canonical(row).decode("utf-8") + "\n")
                        stream.flush()
    finally:
        try:
            await engine.close()
        except Exception as exc:
            errors.append("close_failed:" + type(exc).__name__)
    setup = {"rows": setup_rows, "shared_setup_elapsed_ms": shared_setup_ms,
             "preparation_elapsed_ms": prepared.get("elapsed_ms", 0),
             "physical_index_elapsed_ms": physical_index_ms,
             "errors": errors, "physical_setup_cost_usd": None,
             "physical_spend_note": "Standalone per-arm allocations are not a physical invoice total."}
    write_json(output / "setup.json", setup)
    protected = ("manifest.json", "prepared.json", "inference/dataset.json", "setup.json", "predictions.jsonl")
    write_json(output / "predictions.seal.json", {"run_id": run_id,
               "files": {name: file_hash(output / name) for name in protected}})
    return manifest


def replay(source: Path, output: Path | None = None) -> dict:
    from .score import score_run
    expected = read_json(source / "summary.json")
    result = score_run(source, write=False)
    if canonical(expected) != canonical(result):
        raise ValueError("Replay differs from the saved summary")
    if output is not None:
        output.mkdir(parents=True, exist_ok=False)
        write_json(output / "summary.json", result)
        write_json(output / "replay.json", {"source_manifest_sha256": file_hash(source / "manifest.json"),
                   "source_summary_sha256": file_hash(source / "summary.json"), "exact_match": True})
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("train", "dev", "test"))
    parser.add_argument("--limit-docs", type=int)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--replay", type=Path, metavar="RUN_DIRECTORY")
    args = parser.parse_args(argv)
    if args.replay:
        if args.split or args.limit_docs is not None:
            parser.error("--replay cannot be combined with --split or --limit-docs")
        result = replay(args.replay.resolve(), args.output.resolve() if args.output else None)
    else:
        split = args.split or "train"
        if args.limit_docs is not None and (split == "test" or args.limit_docs <= 0):
            parser.error("--limit-docs must be positive and is allowed only for train/dev")
        output = args.output or Path("benchmark/results") / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8])
        output = output.resolve()
        output.mkdir(parents=True, exist_ok=False)
        command = [sys.executable, "-m", "benchmark.prepare", "--split", split, "--output", str(output)]
        if args.limit_docs is not None:
            command += ["--limit-docs", str(args.limit_docs)]
        # Separate trusted preparation and scoring processes from model inference.
        subprocess.run(command, check=True)
        asyncio.run(predict(output))
        subprocess.run([sys.executable, "-m", "benchmark.score", "--output", str(output)], check=True)
        result = read_json(output / "summary.json")
    print(canonical(result).decode("utf-8"))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        print("Benchmark failed: " + str(redacted(str(exc))), file=sys.stderr)
        raise SystemExit(1)
