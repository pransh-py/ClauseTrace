"""Strict offline scorer. Labels are opened only after prediction sealing."""
from __future__ import annotations

import argparse
import math
from pathlib import Path
import random
import statistics

from .common import (ARMS, LABELS, canonical, digest, file_hash, number,
                     read_json, read_jsonl, write_json)


def percentile(values: list[float], probability: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * probability
    lo, hi = math.floor(position), math.ceil(position)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (position - lo)


def classification(rows: list[dict]) -> dict:
    f1, recalls = [], {}
    for label in LABELS:
        tp = sum(r["gold"] == label and r["label"] == label for r in rows)
        fp = sum(r["gold"] != label and r["label"] == label for r in rows)
        fn = sum(r["gold"] == label and r["label"] != label for r in rows)
        f1.append(2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0)
        recalls[label] = tp / (tp + fn) if tp + fn else 0
    return {"questions": len(rows), "correct": sum(r["correct"] for r in rows),
            "accuracy": sum(r["correct"] for r in rows) / len(rows),
            "macro_f1": sum(f1) / len(LABELS), "contradiction_recall": recalls["Contradiction"]}


def summarize(rows: list[dict], setup_rows: list[dict], shared_ms: float) -> dict:
    n = len(rows)
    if not n:
        raise ValueError("Cannot score an empty run")
    evidence = [r for r in rows if r["gold_evidence"]]
    query_complete = all(r["accounting_complete"] and number(r["cost_usd"]) for r in rows)
    setup_complete = all(r["accounting_complete"] and number(r["cost_usd"]) for r in setup_rows)
    query_cost = sum(r["cost_usd"] for r in rows if number(r["cost_usd"]))
    setup_cost = sum(r["cost_usd"] for r in setup_rows if number(r["cost_usd"]))
    latencies = [r["elapsed_ms"] for r in rows]
    return {**classification(rows),
            "invalid_predictions": sum(r["label"] is None for r in rows),
            "citation_validity": sum(r["citation_valid"] for r in rows) / n,
            "annotated_questions": len(evidence),
            "complete_evidence_questions": sum(r["evidence_complete"] for r in evidence),
            "complete_evidence_coverage": sum(r["evidence_complete"] for r in evidence) / len(evidence) if evidence else None,
            "accounting_complete": query_complete and setup_complete,
            "known_query_cost_usd": query_cost, "known_setup_cost_usd": setup_cost,
            "query_cost_usd": query_cost if query_complete else None,
            "setup_cost_usd": setup_cost if setup_complete else None,
            "mean_query_cost_usd": query_cost / n if query_complete else None,
            "setup_cost_per_question_usd": setup_cost / n if setup_complete else None,
            "fully_loaded_cost_per_question_usd": (query_cost + setup_cost) / n if query_complete and setup_complete else None,
            "setup_elapsed_ms": shared_ms + sum(r["elapsed_ms"] for r in setup_rows),
            "mean_latency_ms": statistics.mean(latencies), "p50_latency_ms": statistics.median(latencies),
            "p95_latency_ms": percentile(latencies, .95), "timeouts": sum(r["timeout"] for r in rows)}


def paired(left: list[dict], right: list[dict], seed: int, draws: int) -> dict:
    right_by_key = {(r["agreement_id"], r["hypothesis_id"]): r for r in right}
    clusters = {}
    wins = losses = 0
    for a in left:
        b = right_by_key[(a["agreement_id"], a["hypothesis_id"])]
        diff = int(a["correct"]) - int(b["correct"])
        wins += diff > 0
        losses += diff < 0
        clusters.setdefault(a["agreement_id"], []).append(diff)
    documents = sorted(clusters)
    totals = {did: sum(clusters[did]) for did in documents}
    sizes = {did: len(clusters[did]) for did in documents}
    rng, samples = random.Random(seed), []
    for _ in range(draws):
        selection = rng.choices(documents, k=len(documents))
        samples.append(sum(totals[did] for did in selection) / sum(sizes[did] for did in selection))
    low, high = percentile(samples, .025), percentile(samples, .975)
    return {"wins": wins, "losses": losses, "ties": len(left) - wins - losses,
            "accuracy_difference": (wins - losses) / len(left), "ci95": [low, high],
            "bootstrap_draws": draws, "bootstrap_seed": seed,
            "gain_uncertain": low <= 0 <= high}


def score_run(output: Path, write: bool = True) -> dict:
    seal = read_json(output / "predictions.seal.json")
    required = {"manifest.json", "prepared.json", "inference/dataset.json", "setup.json", "predictions.jsonl"}
    if set(seal["files"]) != required:
        raise ValueError("Incomplete prediction seal")
    for name, expected in seal["files"].items():
        if file_hash(output / name) != expected:
            raise ValueError("Sealed artifact changed: " + name)
    manifest, prepared = read_json(output / "manifest.json"), read_json(output / "prepared.json")
    if manifest["run_id"] != seal["run_id"] or manifest["prepared_sha256"] != file_hash(output / "prepared.json"):
        raise ValueError("Run identity mismatch")
    sanitized = read_json(output / "inference/dataset.json")
    if digest(sanitized) != prepared["sanitized_digest"]:
        raise ValueError("Sanitized input differs")
    documents, questions = sanitized["documents"], sanitized["questions"]
    if (len(documents) != prepared["documents"] or len(questions) != prepared["hypotheses"] or
        len(documents) * len(questions) != prepared["expected_questions"]):
        raise ValueError("Dataset denominator mismatch")
    if prepared["split"] == "test" and (len(documents) != 123 or len(questions) != 17 or
                                        prepared.get("limit_docs") is not None):
        raise ValueError("Partial official test results are forbidden")
    # Gold and train-majority values are first parsed in this separate scoring stage.
    gold, majority = read_json(output / "scoring/gold.json"), read_json(output / "scoring/majority.json")
    if set(gold) != {d["id"] for d in documents} or set(majority) != set(questions):
        raise ValueError("Scoring inputs have missing or extra keys")
    if digest(gold) != prepared["gold_digest"]:
        raise ValueError("Gold input changed after preparation")
    if digest(majority) != prepared["majority_digest"]:
        raise ValueError("Training-majority input changed")
    expected = {(d["id"], hid, arm) for d in documents for hid in questions for arm in ARMS}
    rows, observed = read_jsonl(output / "predictions.jsonl"), set()
    document_map = {d["id"]: d for d in documents}
    comparison_digests = {}
    for row in rows:
        key = (row["agreement_id"], row["hypothesis_id"], row["arm"])
        if key not in expected or key in observed:
            raise ValueError("Duplicate or unexpected prediction key")
        observed.add(key)
        did, hid, _ = key
        if row["run_id"] != manifest["run_id"] or row["split"] != prepared["split"]:
            raise ValueError("Prediction belongs to another run/split")
        pair_key = key[:2]
        expected_digest = digest({"engine": manifest["engine"], "document": prepared["document_digests"][did],
                                  "hypothesis": questions[hid], "source_token_cap": manifest["source_token_cap"]})
        if row["comparability_digest"] != expected_digest:
            raise ValueError("Unequal source/model/prompt comparability fingerprint")
        comparison_digests.setdefault(pair_key, set()).add(row["comparability_digest"])
        if not number(row["elapsed_ms"]):
            raise ValueError("Invalid question latency")
        doc, answer = document_map[did], gold[did][hid]
        from .run import validate_output
        checked = validate_output(row, len(doc["spans"]))
        if row["label"] is not None and checked["label"] != row["label"]:
            raise ValueError("Prediction bypasses strict answer validation")
        if row["accounting_complete"] != checked["accounting_complete"]:
            raise ValueError("Accounting flag disagrees with the attempt ledger")
        if row["ended_monotonic_ns"] < row["started_monotonic_ns"] or not math.isclose(
                row["elapsed_ms"], (row["ended_monotonic_ns"] - row["started_monotonic_ns"]) / 1e6,
                abs_tol=1e-6, rel_tol=1e-9):
            raise ValueError("Question timing does not match its monotonic timestamps")
        if any(type(i) is not int or not 0 <= i < len(doc["spans"]) for i in row["retrieved"]):
            raise ValueError("Out-of-scope retrieved evidence")
        if row["retrieved_offsets"] != [doc["spans"][i] for i in row["retrieved"]]:
            raise ValueError("Evidence offsets do not match their source")
        if answer["label"] not in LABELS:
            raise ValueError("Invalid gold label")
        row["gold"] = answer["label"]
        row["gold_evidence"] = answer["evidence"]
        row["correct"] = row["label"] == answer["label"] and row["error"] is None
        row["evidence_complete"] = set(answer["evidence"]).issubset(row["retrieved"])
    if observed != expected or any(len(values) != 1 for values in comparison_digests.values()):
        raise ValueError("Missing predictions or cross-arm comparability mismatch")
    setup = read_json(output / "setup.json")
    setup_keys = [(r["agreement_id"], r["arm"]) for r in setup["rows"]]
    if len(setup_keys) != len(set(setup_keys)) or set(setup_keys) != {(d["id"], a) for d in documents for a in ARMS}:
        raise ValueError("Setup allocations missing or duplicated")
    arms, shared_ms = {}, setup["shared_setup_elapsed_ms"] + setup["preparation_elapsed_ms"]
    for arm in ARMS:
        arm_rows = [r for r in rows if r["arm"] == arm]
        arm_setup = [r for r in setup["rows"] if r["arm"] == arm]
        arms[arm] = summarize(arm_rows, arm_setup, shared_ms)
        for row in arm_rows:
            allocation = arms[arm]["setup_cost_per_question_usd"]
            row["setup_allocated_cost_usd"] = allocation
            row["fully_loaded_cost_usd"] = (row["cost_usd"] + allocation if
                row["accounting_complete"] and allocation is not None else None)
    reference = []
    for doc in documents:
        for hid in sorted(questions):
            label = majority[hid]
            if label not in LABELS:
                raise ValueError("Invalid training-majority label")
            reference.append({"run_id": manifest["run_id"], "split": prepared["split"],
                              "agreement_id": doc["id"], "hypothesis_id": hid, "arm": "train_majority",
                              "label": label, "gold": gold[doc["id"]][hid]["label"],
                              "correct": label == gold[doc["id"]][hid]["label"]})
    arms["train_majority"] = {**classification(reference), "query_cost_usd": 0,
                              "uses_answer_model": False, "latency_measured": False}
    comparisons = {}
    for other in ("dense", "hybrid"):
        comparisons["graph-minus-" + other] = paired([r for r in rows if r["arm"] == "graph"],
                                                    [r for r in rows if r["arm"] == other],
                                                    manifest["seed"], manifest["bootstrap_draws"])
    result = {"schema_version": 1, "run_id": manifest["run_id"], "split": prepared["split"],
              "headline_eligible": prepared["headline_eligible"], "manifest_sha256": file_hash(output / "manifest.json"),
              "prediction_rows": len(rows), "reference_rows": len(reference), "arms": arms,
              "comparisons": comparisons, "cost_basis": manifest["cost_basis"],
              "setup_errors": setup["errors"], "official_accuracy_gain_observed":
              prepared["headline_eligible"] and arms["graph"]["accuracy"] > arms["dense"]["accuracy"]}
    if write:
        write_json(output / "summary.json", result)
        for name, records in (("scored.jsonl", rows), ("reference.jsonl", reference)):
            (output / name).write_bytes(b"".join(canonical(r) + b"\n" for r in records))
        write_json(output / "measurements.json", {"run_id": manifest["run_id"],
                   "command": f"python -m benchmark.run --split {prepared['split']}",
                   "inputs": seal["files"], "output": "summary.json", "fields": ["arms", "comparisons"],
                   "note": "This manifest covers this run only, not historical research or product assumptions."})
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    score_run(args.output)


if __name__ == "__main__":
    main()
