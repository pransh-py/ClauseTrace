"""Produce a replay-verified, text-free development comparison."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmark.common import ARMS, file_hash, read_json, read_jsonl, write_json
from benchmark.model_study.compare import paired_rows
from benchmark.model_study.protocol import SIZES
from benchmark.model_study.run import score


def public_pair(left, right):
    record = {k: left[k] for k in ("agreement_id", "hypothesis_id", "arm", "source_tokens")}
    record["complete_evidence"] = left["evidence_complete"] if left["gold_evidence"] else None
    record["input_tokens"] = left["attempts"][0]["input_tokens"]
    for size, row in zip(SIZES, (left, right)):
        record.update({size + "_correct": row["correct"], size + "_ms": row["elapsed_ms"],
                       size + "_api_usd": row["cost_usd"],
                       size + "_api_with_setup_usd": row["fully_loaded_cost_usd"],
                       size + "_citation_valid": row["citation_valid"],
                       size + "_failed": bool(row["error"])})
    return record


def contrast(c):
    lo, hi = c["ci95"]
    return f'{100*c["accuracy_difference"]:+.2f} | [{100*lo:+.2f}, {100*hi:+.2f}]'


def contradiction_counts(rows):
    found = [r for r in rows if r["gold"] == "Contradiction" and r["gold_evidence"]
             and r["evidence_complete"]]
    counts = [sum(r["label"] == label for r in found)
              for label in ("Contradiction", "Entailment", "NotMentioned")]
    return len(found), *counts, len(found)-sum(counts)


def render(report, rows):
    names = {"small": "1.7B", "large": "4B"}
    lines = [
        "# Does a larger answer model use the extra evidence?",
        "",
        "Exploratory ContractNLI development split · 61 agreements × 17 statements. "
        "Each cell has 1,037 answers. Every model pair used the same ordered passages and prompt. "
        "The registered test results remain separate.",
        "",
        "## Primary estimate",
        "",
        "A positive interaction means the larger model gained more accuracy with graph retrieval "
        "than with vector retrieval. The hybrid comparison isolates the graph expansion step. "
        "All changes and intervals below are in percentage points.",
        "",
        "| Change in graph advantage from 1.7B to 4B | Net answers | Change | 95% interval |",
        "|---|---:|---:|---:|",
    ]
    for arm in ("dense", "hybrid"):
        c = report["against"][arm]["interaction"]
        lines.append(f'| Against {arm} | {c["net_answers"]:+d} | {contrast(c)} |')
    lines += [
        "",
        "## Answer quality",
        "",
        "| Qwen3 | Retrieval | Correct | Accuracy | Macro F1 | Contradictions found | Full evidence | Invalid |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    quality, times, citation, changes = [], [], [], []
    for size in SIZES:
        name = names[size]
        run = report["runs"][size]
        for arm in ARMS:
            a = run["arms"][arm]
            b = report["answer_audit"][size][arm]
            quality.append(f'| {name} | {arm} | {a["correct"]} | {a["accuracy"]:.2%} | '
                           f'{a["macro_f1"]:.4f} | {b["contradictions_found"]}/{b["contradictions"]} | '
                           f'{a["complete_evidence_coverage"]:.2%} | {a["invalid_predictions"]} |')
            cost = a["fully_loaded_cost_per_question_usd"]
            amount = "unknown" if cost is None else f"{cost:.6f}"
            times.append(f'| {name} | {arm} | {a["mean_latency_ms"]:.1f} | {a["p50_latency_ms"]:.1f} | '
                         f'{a["p95_latency_ms"]:.1f} | {a["setup_elapsed_ms"]/1000:.1f} | {amount} |')
            citation.append(f'| {name} | {arm} | {b["correct_and_gold_cited"]}/{b["annotated"]} | '
                            f'{b["complete_but_incorrect"]}/{a["complete_evidence_questions"]} | '
                            f'{b["not_mentioned_predictions"]} |')
        for other in ("dense", "hybrid"):
            changes.append((f"{name} graph minus {other}", run["comparisons"]["graph-minus-" + other]))
    reference = report["runs"]["small"]["arms"]["train_majority"]
    lines += quality + [
        "",
        f'The per-statement training majority scored {reference["correct"]}/1037 '
        f'({reference["accuracy"]:.2%}) without reading any contract.',
        "",
        "## Paired differences",
        "",
        "| Comparison | Change | 95% interval | Wins | Losses | Ties |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for arm in ARMS:
        changes.append((f"4B minus 1.7B, {arm}", report["upgrade"][arm]))
    for label, c in changes:
        lines.append(f'| {label} | {contrast(c)} | {c["wins"]} | {c["losses"]} | {c["ties"]} |')
    lines += [
        "",
        "Intervals use 2,000 paired whole-agreement resamples with seed 70. "
        "A tie includes cases where both answers were wrong. Secondary comparisons are descriptive.",
        "",
        "## Where the evidence changed",
        "",
        "Each body cell shows the number correct. Recovered means the graph method alone "
        "returned all annotated spans. Displaced means the control alone returned them all. "
        "The group with no annotated spans is separate. The prompts can differ in other ways, "
        "so these groups cannot isolate the effect of a particular clause.",
        "",
        "| Control | Complete evidence | Questions | 1.7B control | 1.7B graph | 4B control | 4B graph |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for arm in ("dense", "hybrid"):
        for key in ("recovered", "displaced", "both", "neither", "unannotated"):
            group = report["against"][arm]["evidence"][key]
            counts = " | ".join(str(group[s][a + "_correct"]) for s in SIZES for a in ("control", "graph"))
            lines.append(f'| {arm} | {key} | {group["questions"]} | {counts} |')
    lines += [
        "",
        "## Reading and citing",
        "",
        "| Qwen3 | Retrieval | Correct with a gold citation / annotated | Wrong despite full evidence / full | NotMentioned predictions |",
        "|---|---|---:|---:|---:|",
    ] + citation + [
        "",
        "A gold citation overlaps at least one annotated span. This check alone cannot establish legal support.",
        "",
        "## When the graph found the words but the answer was wrong",
        "",
        "This post-hoc diagnostic selects questions labelled as contradictions with every annotated "
        "passage present in that method’s context. Each row partitions the full-evidence count by the "
        "reader’s output. Supported is particularly important because it reverses the gold reading. "
        "Different retrieval methods can have different denominators.",
        "",
        "| Model | Retrieval | Full evidence | Contradicted | Supported | Unresolved | Invalid |",
        "|---|---|---:|---:|---:|---:|---:|",
    ] + [
        f'| {names[size]} | {arm} | ' + ' | '.join(map(str, contradiction_counts(rows[size][arm]))) + ' |'
        for size in SIZES for arm in ARMS
    ] + [
        "",
        "These counts use the sealed local scored rows. They describe disagreement with the dataset "
        "and cannot identify why the model chose an answer. The public CSV omits individual labels.",
        "",
        "## Cost and latency per question",
        "",
        "| Qwen3 | Retrieval | Mean ms | Median ms | p95 ms | Separate setup seconds | API USD with setup |",
        "|---|---|---:|---:|---:|---:|---:|",
    ] + times + [
        "",
        "Each query includes retrieval, answer generation and validation. Each arm bears its own "
        "standalone setup allocation. Local hardware, electricity and hosting are unpriced. "
        "The models ran sequentially, so machine load may affect latency differences.",
        "",
        f'All {report["paired_prompts"]:,} paired prompts passed. '
        f'Study fingerprint \u0060{report["study_sha256"]}\u0060.',
        "",
        "[Study method](../README.md) · [Per-question pairs](questions.csv) · [Full statistics](comparison.json)",
        "",
    ]
    return "\n".join(lines)


def export(root, target):
    score(root, replay=True)
    report = read_json(root / "comparison.json")
    rows = paired_rows(*(read_jsonl(root / s / "scored.jsonl") for s in SIZES))
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as tmp:
        out = Path(tmp) / "checked"
        out.mkdir()
        (out / "comparison.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        (out / "results.md").write_text(render(report, rows))
        with (out / "questions.csv").open("w", newline="", encoding="utf-8") as f:
            writer = None
            for arm in ARMS:
                for a, b in zip(rows["small"][arm], rows["large"][arm], strict=True):
                    public = public_pair(a, b)
                    if writer is None:
                        writer = csv.DictWriter(f, fieldnames=list(public))
                        writer.writeheader()
                    writer.writerow(public)
        checksums = {p.name: file_hash(p) for p in out.iterdir()}
        write_json(out / "checksums.json", checksums)
        if target.exists():
            if any(file_hash(p) != file_hash(target / p.name) for p in out.iterdir()):
                raise ValueError("Different report exists. Choose a new destination.")
        else:
            out.rename(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    export(args.run, args.output or args.run / "model-report")
