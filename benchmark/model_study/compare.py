"""Matched contrasts across two sealed runs. No model or network access."""
from __future__ import annotations
from collections import defaultdict
import random

from benchmark.common import ARMS, BOOTSTRAP_DRAWS, SEED, digest
from benchmark.score import paired, percentile

from .protocol import SIZES


def indexed(rows):
    result = {}
    for row in rows:
        key = row["agreement_id"], row["hypothesis_id"], row["arm"]
        if key in result or key[2] not in ARMS:
            raise ValueError("Unpaired or duplicate row")
        result[key] = row
    return result


def paired_rows(small, large):
    a, b = indexed(small), indexed(large)
    keys = sorted({key[:2] for key in a})
    if not keys or set(a) != set(b) or len(a) != len(keys) * len(ARMS):
        raise ValueError("Incomplete comparison")
    for key, row in a.items():
        other = b[key]
        for field in ("gold", "gold_evidence", "retrieved", "retrieved_offsets", "source_tokens"):
            if row[field] != other[field]:
                raise ValueError("Different evidence or source: " + field)
        if any(len(r["attempts"]) != 1 for r in (row, other)):
            raise ValueError("Cannot certify a missing or repeated attempt")
        left, right = (r["attempts"][0] for r in (row, other))
        prompt = left.get("prompt_sha256")
        if (not isinstance(prompt, str) or len(prompt) != 64 or
                right.get("prompt_sha256") != prompt or not left.get("input_tokens") or
                left["input_tokens"] != right.get("input_tokens")):
            raise ValueError("Different prompts")
    return {size: {arm: [data[k + (arm,)] for k in keys] for arm in ARMS}
            for size, data in zip(SIZES, (a, b))}


def interaction(cells, arm):
    """Resample the per-question difference of differences in whole NDA clusters."""
    clusters = defaultdict(list)
    for g1, b1, g4, b4 in zip(*(cells[s][a] for s in SIZES for a in ("graph", arm)), strict=True):
        delta = (g4["correct"] - b4["correct"]) - (g1["correct"] - b1["correct"])
        clusters[g1["agreement_id"]].append(delta)
    docs = sorted(clusters)
    totals = {k: sum(v) for k, v in clusters.items()}

    def effect(sample):
        return sum(totals[k] for k in sample) / sum(len(clusters[k]) for k in sample)

    rng = random.Random(SEED)
    draws = [effect(rng.choices(docs, k=len(docs))) for _ in range(BOOTSTRAP_DRAWS)]
    return {"net_answers": sum(totals.values()), "accuracy_difference": effect(docs),
            "ci95": [percentile(draws, p) for p in (.025, .975)]}


def strata(cells, arm):
    groups = {k: [] for k in ("both", "recovered", "displaced", "neither", "unannotated")}
    for i, (g, b) in enumerate(zip(cells["small"]["graph"], cells["small"][arm], strict=True)):
        if not g["gold_evidence"]:
            key = "unannotated"
        elif g["evidence_complete"]:
            key = "both" if b["evidence_complete"] else "recovered"
        else:
            key = "displaced" if b["evidence_complete"] else "neither"
        groups[key].append(i)
    output = {}
    for group, indexes in groups.items():
        item = {"questions": len(indexes)}
        for size in SIZES:
            gr = [cells[size]["graph"][i] for i in indexes]
            base = [cells[size][arm][i] for i in indexes]
            item[size] = {"graph_correct": sum(r["correct"] for r in gr),
                          "control_correct": sum(r["correct"] for r in base),
                          "wins": sum(g["correct"] and not b["correct"]
                                      for g, b in zip(gr, base)),
                          "losses": sum(b["correct"] and not g["correct"]
                                        for g, b in zip(gr, base))}
        output[group] = item
    return output


def audit_answers(rows):
    annotated = [r for r in rows if r["gold_evidence"]]
    contradictions = [r for r in rows if r["gold"] == "Contradiction"]
    return {"annotated": len(annotated), "contradictions": len(contradictions),
            "contradictions_found": sum(r["correct"] for r in contradictions),
            "not_mentioned_predictions": sum(r["label"] == "NotMentioned" for r in rows),
            "correct_and_gold_cited": sum(r["correct"] and bool(set(r["cited"]) & set(r["gold_evidence"]))
                                          for r in annotated),
            "complete_but_incorrect": sum(r["evidence_complete"] and not r["correct"] for r in annotated)}


def compare(small, large):
    cells = paired_rows(small, large)
    return {"paired_prompts": len(small), "bootstrap_seed": SEED, "bootstrap_draws": BOOTSTRAP_DRAWS,
            "prompt_ledger_sha256": digest([r["attempts"][0]["prompt_sha256"]
                                            for a in ARMS for r in cells["small"][a]]),
            "answer_audit": {s: {a: audit_answers(cells[s][a]) for a in ARMS} for s in SIZES},
            "upgrade": {a: paired(cells["large"][a], cells["small"][a], SEED, BOOTSTRAP_DRAWS)
                        for a in ARMS},
            "against": {a: {"interaction": interaction(cells, a), "evidence": strata(cells, a)}
                        for a in ("dense", "hybrid")}}
