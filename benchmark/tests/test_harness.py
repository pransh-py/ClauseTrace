from __future__ import annotations

import asyncio
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmark.common import ARMS, canonical, digest, git_blob_hash, read_json, write_json
from benchmark.prepare import majority, parse_dataset, verify_bytes, prepare
from benchmark.run import predict, validate_output, replay, main
from benchmark.score import score_run


def tiny():
    return {"labels": {"q1": {"hypothesis": "Sharing is allowed."}, "q2": {"hypothesis": "Duties survive."}},
            "documents": [{"id": "d1", "text": "Sharing. Survival.", "spans": [[0, 8], [9, 18]],
                           "url": "not-an-inference-input", "annotation_sets": [{"annotations": {
                               "q1": {"choice": "Entailment", "spans": [0]},
                               "q2": {"choice": "NotMentioned", "spans": []}}}]},
                          {"id": "d2", "text": "No sharing. Survives.", "spans": [[0, 11], [12, 21]],
                           "annotation_sets": [{"annotations": {
                               "q1": {"choice": "Contradiction", "spans": [0]},
                               "q2": {"choice": "Entailment", "spans": [1]}}}]}]}


class FakeEngine:
    def __init__(self, workspace):
        self.workspace = workspace
        self.closed = 0
        self.docs = {}

    async def setup(self):
        pass

    def manifest(self):
        return {"model_revision": "synthetic-not-a-benchmark-model", "source_token_cap": 800}

    async def index(self, doc):
        assert set(doc) == {"id", "text", "spans"}
        self.docs[doc["id"]] = doc
        return {arm: {"cost_usd": .1, "elapsed_ms": 2} for arm in ARMS}

    async def ask(self, doc_id, hypothesis, arm):
        # These synthetic responses intentionally do not receive a gold label.
        label = "Entailment"
        if doc_id == "d1" and "survive" in hypothesis:
            label = "NotMentioned"
        if doc_id == "d2" and "Sharing" in hypothesis and arm == "graph":
            label = "Contradiction"
        cited = [] if label == "NotMentioned" else [0]
        return {"label": label, "retrieved": [0, 1], "cited": cited, "path": [],
                "source_tokens": 6, "cost_usd": .003,
                "attempts": [{"cost_usd": .001}, {"cost_usd": .002}], "error": None}

    async def close(self):
        self.closed += 1


class FailingEngine(FakeEngine):
    async def ask(self, *args):
        raise TimeoutError("a secret must not be copied into the record")


class IndexFailureEngine(FakeEngine):
    async def index(self, doc):
        raise RuntimeError("failed index")


class HarnessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def prepared(self):
        docs, questions, gold = parse_dataset(tiny(), 2, 2)
        sanitized = {"documents": docs, "questions": questions}
        write_json(self.root / "inference/dataset.json", sanitized)
        write_json(self.root / "scoring/gold.json", gold)
        reference = majority(gold, questions)
        write_json(self.root / "scoring/majority.json", reference)
        write_json(self.root / "prepared.json", {
            "split": "dev", "documents": 2, "hypotheses": 2, "expected_questions": 4,
            "headline_eligible": False, "elapsed_ms": 0, "sanitized_digest": digest(sanitized),
            "gold_digest": digest(gold), "majority_digest": digest(reference),
            "document_digests": {d["id"]: {"text": digest(d["text"]), "spans": digest(d["spans"])} for d in docs}})
        return docs

    def test_sanitization_and_full_training_majority(self):
        docs, questions, gold = parse_dataset(tiny(), 2, 2)
        self.assertEqual(set(docs[0]), {"id", "text", "spans"})
        self.assertNotIn("annotation", canonical(docs).decode())
        self.assertEqual(majority(gold, questions), {"q1": "Entailment", "q2": "Entailment"})

    def test_hash_verification_detects_tampering(self):
        raw = b'{"fake":true}'
        pin = {"bytes": len(raw), "git_blob_sha1": git_blob_hash(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        self.assertEqual(verify_bytes(raw, pin), pin["sha256"])
        with self.assertRaises(ValueError):
            verify_bytes(raw[:-1] + b"x", pin)

    def test_bad_gold_rejected(self):
        data = tiny()
        data["documents"][0]["annotation_sets"][0]["annotations"]["q1"]["spans"] = [99]
        with self.assertRaises(ValueError):
            parse_dataset(data)

    def test_strict_evidence_label_and_budget(self):
        raw = {"label": "Entailment", "retrieved": [0], "cited": [1], "path": [],
               "source_tokens": 801, "cost_usd": 0, "attempts": [], "error": None}
        out = validate_output(raw, 2)
        self.assertIsNone(out["label"])
        self.assertIn("citation", out["error"])
        self.assertIn("token", out["error"])
        raw.update(label="NotMentioned", retrieved=[], cited=[], source_tokens=0)
        self.assertEqual(validate_output(raw, 2)["label"], "NotMentioned")
        raw["error"] = "graph unavailable"
        self.assertIsNone(validate_output(raw, 2)["label"])

    def test_unknown_cost_is_not_zero(self):
        out = validate_output({"label": None, "retrieved": [], "cited": [], "path": [],
                               "source_tokens": 0, "cost_usd": None, "attempts": [], "error": "failed"}, 2)
        self.assertIsNone(out["cost_usd"])
        self.assertFalse(out["accounting_complete"])

    def test_retry_cost_reconciliation(self):
        raw = {"label": "NotMentioned", "retrieved": [], "cited": [], "path": [],
               "source_tokens": 0, "cost_usd": .003, "attempts": [{"cost_usd": .001}, {"cost_usd": .002}], "error": None}
        self.assertTrue(validate_output(raw, 2)["accounting_complete"])
        raw["cost_usd"] = .002
        self.assertFalse(validate_output(raw, 2)["accounting_complete"])

    def test_runner_scoring_and_exact_replay(self):
        self.prepared()
        engine = FakeEngine(self.root / "engine")
        asyncio.run(predict(self.root, lambda workspace: engine))
        self.assertEqual(engine.closed, 1)
        report = score_run(self.root)
        self.assertEqual(report["arms"]["graph"]["accuracy"], 1)
        self.assertEqual(report["arms"]["dense"]["accuracy"], .75)
        self.assertEqual(report["arms"]["dense"]["questions"], 4)
        self.assertAlmostEqual(report["arms"]["dense"]["mean_query_cost_usd"], .003)
        self.assertAlmostEqual(report["arms"]["dense"]["setup_cost_usd"], .2)
        self.assertEqual(replay(self.root), report)
        with patch.dict("sys.modules", {"clausetrace.engine": None}):
            self.assertEqual(replay(self.root), report)

    def test_all_failures_keep_denominator_and_unknown_billing(self):
        self.prepared()
        engine = FailingEngine(self.root / "engine")
        asyncio.run(predict(self.root, lambda workspace: engine))
        report = score_run(self.root)
        for arm in ARMS:
            self.assertEqual(report["arms"][arm]["accuracy"], 0)
            self.assertEqual(report["arms"][arm]["invalid_predictions"], 4)
            self.assertIsNone(report["arms"][arm]["mean_query_cost_usd"])
            self.assertGreaterEqual(report["arms"][arm]["mean_latency_ms"], 0)
        self.assertEqual(engine.closed, 1)
        self.assertNotIn("a secret", (self.root / "predictions.jsonl").read_text())

    def test_mutated_prediction_rejected_by_replay(self):
        self.prepared()
        asyncio.run(predict(self.root, FakeEngine))
        score_run(self.root)
        p = self.root / "predictions.jsonl"
        p.write_text(p.read_text() + p.read_text().splitlines()[0] + "\n")
        with self.assertRaises(ValueError):
            replay(self.root)

    def test_missing_duplicate_and_cross_scope_records_rejected(self):
        self.prepared()
        asyncio.run(predict(self.root, FakeEngine))
        # A new, self-consistent seal must still not bypass expected-key equality.
        p = self.root / "predictions.jsonl"
        rows = p.read_text().splitlines()
        p.write_text("\n".join(rows[:-1]) + "\n")
        seal = read_json(self.root / "predictions.seal.json")
        from benchmark.common import file_hash
        seal["files"]["predictions.jsonl"] = file_hash(p)
        write_json(self.root / "predictions.seal.json", seal)
        with self.assertRaises(ValueError):
            score_run(self.root)

    def test_official_subset_rejected_before_fetch_or_output_creation(self):
        with patch("benchmark.prepare.fetch") as fetch:
            with self.assertRaises(ValueError):
                prepare(self.root / "never-created", "test", 1)
            fetch.assert_not_called()
        with self.assertRaises(SystemExit) as exc:
            main(["--split", "test", "--limit-docs", "1", "--output", str(self.root / "cli-never-created")])
        self.assertEqual(exc.exception.code, 2)
        self.assertFalse((self.root / "cli-never-created").exists())

    def test_changed_gold_rejected_after_prediction_sealing(self):
        self.prepared()
        asyncio.run(predict(self.root, FakeEngine))
        path = self.root / "scoring/gold.json"
        gold = read_json(path)
        gold["d1"]["q1"]["label"] = "Contradiction"
        write_json(path, gold)
        with self.assertRaises(ValueError):
            score_run(self.root)

    def test_index_failure_keeps_every_question_and_marks_setup_unknown(self):
        self.prepared()
        engine = IndexFailureEngine(self.root / "engine")
        asyncio.run(predict(self.root, lambda workspace: engine))
        report = score_run(self.root)
        self.assertEqual(report["prediction_rows"], 12)
        for arm in ARMS:
            self.assertEqual(report["arms"][arm]["questions"], 4)
            self.assertIsNone(report["arms"][arm]["setup_cost_usd"])
            self.assertFalse(report["arms"][arm]["accounting_complete"])
        self.assertEqual(engine.closed, 1)


if __name__ == "__main__":
    unittest.main()
