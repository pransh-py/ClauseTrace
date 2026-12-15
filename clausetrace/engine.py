"""Shared check interface for the interactive site and the isolated evaluation runner."""
from __future__ import annotations
import hashlib
from importlib.metadata import version
from pathlib import Path
import secrets
import time

from .config import BGE, BGE_REV, LLM, LLM_REV, CAP, WINDOW, GRAPH_IMAGE
from .graph import EvidenceGraph, passages, source_key
from .retrieval import Encoder, PassageIndex
from .answer import Answerer, PROMPT
from .prepare import verify_models


class Engine:
    def __init__(self, workspace: Path):
        self.workspace = workspace
        self.encoder = self.answerer = self.graph = self.indexed = None
        self.doc_id = None
        self.build = secrets.token_hex(12)

    def manifest(self):
        return {
            "model":LLM, "model_revision":LLM_REV, "embedding":BGE, "embedding_revision":BGE_REV,
            "graph":GRAPH_IMAGE, "selfgraph":version("selfgraph"), "mlx_lm":version("mlx-lm"),
            "prompt_sha256":source_key(PROMPT), "prompt":PROMPT,
            "source_token_cap":CAP, "window_tokens":WINDOW, "decoding":"greedy class then cited slot",
            "graph_extraction":"SelfGraph regex NER + deterministic legal relationships",
            "physical_meter":"USD for external API usage only. Local CPU, GPU, power and hardware excluded.",
            "pricing":{"input_per_million_usd":0,"output_per_million_usd":0},
            "code":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
                    sorted(Path(__file__).parent.glob("*.py")) if p.stem in
                    {"engine","retrieval","answer","config","graph","prepare"}}}

    async def setup(self):
        verify_models()
        self.encoder = Encoder()
        self.answerer = Answerer()

    async def index(self, doc):
        if set(doc) != {"id","text","spans"}:
            raise ValueError("Only document ID, text and offsets allowed")
        self.doc_id = None
        if self.graph is not None:
            await self.graph.close()
        index = PassageIndex(self.encoder, passages(doc))
        t0 = time.perf_counter()
        ns = "ct_" + self.build + "_" + source_key(str(doc["id"]) + doc["text"])[:16]
        graph = EvidenceGraph(ns, doc)
        try:
            result = await graph.ingest(doc)
            readback = await graph.links()
            if {r.id for r in result.relations} != {r["id"] for r in readback}:
                raise RuntimeError("Unverified graph revision")
        except BaseException:
            await graph.close()
            raise
        self.graph, self.indexed, self.doc_id = graph, index, str(doc["id"])
        graph_ms = (time.perf_counter()-t0)*1000
        return {arm:dict(cost_usd=0.0,elapsed_ms=ms) for arm,ms in (
            ("dense",index.dense_ms),("hybrid",index.hybrid_ms),("graph",index.hybrid_ms+graph_ms))}

    async def ask(self, doc_id, hypothesis, arm):
        if not self.doc_id or str(doc_id)!=self.doc_id:
            raise ValueError("Wrong document scope")
        t0 = time.perf_counter()
        ids, path, budget = await self.indexed.pack(hypothesis, arm, self.graph)
        t1 = time.perf_counter()
        label, cited, usage = self.answerer.classify(hypothesis, ids, self.indexed.texts)
        if not set(cited).issubset(ids) or (label != "NotMentioned" and not cited):
            raise ValueError("Ungrounded answer")
        usage.update(retrieval_ms=(t1-t0)*1000, inference_ms=(time.perf_counter()-t1)*1000)
        return dict(label=label, retrieved=ids, cited=cited, path=path, source_tokens=budget,
                    cost_usd=0.0, attempts=[usage], error=None)

    async def close(self):
        if self.graph is not None:
            await self.graph.close()
        self.graph = self.answerer = self.encoder = self.indexed = self.doc_id = None
