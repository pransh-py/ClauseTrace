"""Post-hoc error counts. No predictions, prompts or evidence leave the run directory."""
from argparse import ArgumentParser
from pathlib import Path
import json
from tempfile import TemporaryDirectory

from benchmark.common import read_jsonl, write_json
from scripts.report import ARMS, verify


def breakdown(rows):
    paired = {}
    for row in rows:
        key = (row["agreement_id"], row["hypothesis_id"])
        group = paired.setdefault(key, {})
        if row["arm"] in group:
            raise ValueError("Duplicate reading")
        group[row["arm"]] = row
    if not paired or any(set(group) != set(ARMS) for group in paired.values()):
        raise ValueError("Incomplete triples")

    metrics = {}
    for arm in ARMS:
        records = [g[arm] for g in paired.values()]
        covered = [r for r in records if r["gold"] == "Contradiction" and
                   r["gold_evidence"] and r["evidence_complete"]]
        metrics[arm] = {
            "complete_contradictions": {name: sum(r["label"] == name for r in covered)
                                        for name in ("Contradiction", "Entailment", "NotMentioned")},
            "complete_contradictions_total": len(covered),
            "complete_contradictions_invalid": sum(r["label"] is None for r in covered),
            "unresolved": sum(r["label"] == "NotMentioned" for r in records),
            "contradictions": sum(r["gold"] == "Contradiction" for r in records),
            "contradictions_found": sum(r["gold"] == "Contradiction" and r["correct"] for r in records),
            "answers_with_citation": sum(bool(r["cited"]) for r in records),
            "citation_overlaps_gold": sum(bool(set(r["cited"]) & set(r["gold_evidence"])) for r in records),
        }
    output = {"arms": metrics}
    for control in ["dense", "hybrid"]:
        newly_complete = [(g["graph"]["correct"], g[control]["correct"]) for g in paired.values()
                          if g["graph"]["gold_evidence"] and g["graph"]["evidence_complete"]
                          and not g[control]["evidence_complete"]]
        partition = {name:dict(questions=0, graph_correct=0, control_correct=0, net_answers=0)
                     for name in ("graph_only", "both", "control_only", "neither", "unannotated")}
        for group in paired.values():
            g,c=group["graph"],group[control]
            if g["gold_evidence"]!=c["gold_evidence"] or g["gold"]!=c["gold"]:
                raise ValueError("Inconsistent annotations across matched rows")
            if not g["gold_evidence"]:
                label="unannotated"
            elif g["evidence_complete"]:
                label="both" if c["evidence_complete"] else "graph_only"
            else:
                label="control_only" if c["evidence_complete"] else "neither"
            item=partition[label]
            item["questions"]+=1
            item["graph_correct"]+=g["correct"]
            item["control_correct"]+=c["correct"]
            item["net_answers"]+=g["correct"]-c["correct"]
        output["graph_vs_" + control] = {
            "coverage_partition": partition,
            "newly_complete": len(newly_complete),
            "newly_complete_wins": sum(a and not b for a, b in newly_complete),
            "newly_complete_losses": sum(b and not a for a, b in newly_complete),
            "newly_complete_both_wrong": sum(not a and not b for a, b in newly_complete),
        }
    return output


def diagnose(run, target=None):
    with TemporaryDirectory() as folder:
        scratch = Path(folder)
        summary = verify(run, scratch)
        counts = breakdown(read_jsonl(scratch / "scored.jsonl"))
    output = {"analysis": "Post-hoc diagnostics, excluded from the registered outcome",
              "manifest_sha256": summary["manifest_sha256"], "split": summary["split"], **counts}
    if target is not None and target.exists():
        raise ValueError("Use a new diagnostics destination")
    write_json(target if target is not None else run / "diagnostics.json", output)
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("run", type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    diagnose(args.run, args.output)
