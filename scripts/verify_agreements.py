"""Replay local, independently described agreement pairs. No benchmark data or credentials."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
from datetime import date, timedelta
from pathlib import Path

from scripts.review_agreements import payload, session

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = {
    "dated-letter": {
        "12": ("modifies", "one (1) year from the Amendment Date"),
        "13": ("modifies", "one (1) year from the Amendment Date"),
        "23": ("modifies", "three (3) years from the Amendment Date"),
    },
    "logicbio-alexion": {
        "4": ("replaces", "three (3) years after"),
        "6.4": ("replaces", "chancery"),
        "7": ("adds", "standstill"),
        "8": ("adds", "non-solicitation"),
    },
    "dice-lilly": {"ix(a)": ("modifies", "6-month period"), "vi": ("modifies", "october 21, 2023")},
    "equipment-rentals": {"8": ("replaces", "solicit for employment")},
    "letter-agreement": {
        "3": ("modifies", "twenty-four (24) hours"),
        "5": ("modifies", "10 days"),
        "10": ("replaces", "[reserved.]"),
    },
}
QUESTIONS = {
    "dated-letter": (
        "What is the term of this letter agreement and when does it begin?",
        "three (3) years from the Amendment Date",
    ),
    "logicbio-alexion": (
        "How long do confidentiality obligations survive termination?",
        "three (3) years after",
    ),
    "dice-lilly": ("What is the standstill period?", "6-month period"),
    "equipment-rentals": ("What are the restrictions on hiring employees?", "solicit for employment"),
    "letter-agreement": (
        "How quickly must a copy of a new confidentiality agreement be provided?",
        "twenty-four (24) hours",
    ),
}


def norm(text):
    return re.sub(r"\s+", " ", text).casefold()


def check(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def replay(ex, port, ask):
    name = ex["id"]
    files = [ROOT / ".local/nda-examples" / name / doc["file"] for doc in ex["documents"]]
    for path, doc in zip(files, ex["documents"]):
        check(path.is_file(), f"Missing local example {path.name}. See docs/AGREEMENTS.md.")
        check(
            hashlib.sha256(path.read_bytes()).hexdigest() == doc["text_sha256"],
            "Unexpected source revision",
        )
    with session(port) as send:
        start = time.monotonic()
        state = send(documents=payload(files))
        elapsed = time.monotonic() - start
        dates = [d["effective_date"] for d in ex["documents"]]
        check(dates == [d["effective"] for d in state["documents"]], name + " date mismatch")
        day = date.fromisoformat(dates[-1])
        early = send(as_of=(day - timedelta(days=1)).isoformat())
        check(all(c["status"] == "future" for c in early["changes"]), name + " applied too early")
        state = send(as_of=day.isoformat())
        index = {c["id"]: c for c in state["clauses"]}
        for row in index.values():
            text = files[row["doc"]].read_text().strip()
            check(text[row["start"] : row["end"]] == row["text"], "Broken quote offset")
        edits = {c["target"]: c for c in state["changes"] if c["status"] == "applied"}
        check(set(edits) == set(EXPECTED[name]), name + " unexpected edit targets " + str(list(edits)))
        for target, (op, anchor) in EXPECTED[name].items():
            change = edits[target]
            check(change["kind"] == op, name + " operation mismatch")
            text = " ".join(index[k]["text"] for k in change["passages"])
            check(norm(anchor) in norm(text), name + " missing text for " + target)
            if op != "adds":
                check(bool(change["previous"]), name + " missing earlier evidence")
                version = change["version"]
                retained = {piece["id"] for piece in version["pieces"]}
                check(
                    bool(retained.intersection(change["previous"])) == (op != "replaces"),
                    "Invalid retained scope",
                )
                for key in change["previous"]:
                    expected = "active" if key in retained else "superseded"
                    check(index[key]["status"] == expected, "Incorrect version status")
                    if expected == "superseded":
                        check(index[key]["changed_by"] == change["instruction"], "Wrong replacement")
                reconstructed = ""
                for piece in version["pieces"]:
                    row = index[piece["id"]]
                    check(
                        row["start"] <= piece["start"] < piece["end"] <= row["end"], "Invalid fragment"
                    )
                    source = files[row["doc"]].read_text().strip()
                    reconstructed += piece["join"] + source[piece["start"] : piece["end"]]
                check(reconstructed == version["text"], "Reconstruction differs from source")
        if name == "dated-letter":
            check(all("substitution" in c for c in edits.values()), "Missing quoted comparison")
            check(
                not any("Exhibit A" in index[k]["text"] for k in edits["23"]["previous"]),
                "Attachment included",
            )
            check(
                any(c["section"] == "14" and c["status"] == "active" for c in index.values()),
                "Unrelated clause hidden",
            )
            check(
                any(
                    "Standstill Period" in index[k]["text"] and "not to request" in index[k]["text"]
                    for k in edits["13"]["previous"]
                ),
                "Lost section across page break",
            )
        if name == "equipment-rentals":
            check(any("citation" in w for w in state["warnings"]), "Missing suspect citation")
            for section in ("7", "9", "13", "17"):
                check(
                    any(
                        c["section"] == section and not c["doc"] and c["status"] == "active"
                        for c in index.values()
                    ),
                    "Unrelated section changed",
                )
        if name == "letter-agreement":
            check(
                any(c["target"] == "annex i" and c["status"] == "review" for c in state["changes"]),
                "Absent attachment escaped review",
            )
        result = dict(
            example=name,
            documents=len(files),
            passages=len(index),
            relationships=state["relationships"],
            targets=list(edits),
            upload_seconds=round(elapsed, 2),
        )
        if ask:
            start = time.monotonic()
            q, anchor = QUESTIONS[name]
            answer = send(question=q)
            selected = answer["selected"]
            check(not selected or selected in index, "Reader invented a citation")
            hit = lambda k: bool(k and norm(anchor) in norm(index[k]["text"]))
            result.update(
                top_quote=hit(selected),
                in_retrieved=any(hit(item["id"]) for item in answer["path"]),
                question_seconds=round(time.monotonic() - start, 2),
            )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8047)
    parser.add_argument("--ask", action="store_true")
    opts = parser.parse_args()
    fixtures = json.loads((ROOT / "tests/fixtures/nda_examples.json").read_text())
    check(set(e["id"] for e in fixtures["examples"]) == set(EXPECTED), "Missing example")
    for ex in fixtures["examples"]:
        print(json.dumps(replay(ex, opts.port, opts.ask)), flush=True)
