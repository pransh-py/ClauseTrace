"""An NDA inference engine for classification with source citations.

The retrieval projection has no polarity outputs. The separate decision head
only sees the selected rows, in source order, and the claim's text features.
"""

from __future__ import annotations
from hashlib import sha256
from pathlib import Path
import time

from .config import CAP
from .engine import Engine
from .graph import EvidenceGraph, passages, source_key
from .prepare import verify_models
from .retrieval import Encoder, PassageIndex
from .scope_graph import retrieve
from .scope_reader import FrozenQwen, decide, load_heads

REPRESENTATION = (
    "Independent raw text sequences. Qwen3 hidden states 14 and 28 mean pooled, "
    "layer 22 pooled over its last five tokens. No generation or chat template. "
    "Train-only bilinear evidence classifier with explicit null outcome."
)


class ScopeEngine(Engine):
    """Use the same document/answer interface as the original ClauseTrace engine."""

    def __init__(self, workspace, checkpoint):
        super().__init__(workspace)
        self.checkpoint = Path(checkpoint)
        self.reader = self.ranker = None
        self.raw = None
        self.links = []
        self.receipt = {}

    def manifest(self):
        m = super().manifest()
        m.update(
            prompt=REPRESENTATION,
            prompt_sha256=source_key(REPRESENTATION),
            decoding="frozen Qwen + trained evidence head",
            checkpoint_sha256=self.receipt.get("sha256"),
            training_split=self.receipt.get("split"),
            training_source=self.receipt.get("source_sha256"),
            dense="BGE cosine with original window and packing policy",
            hybrid="BGE + BM25 RRF candidate pool, Qwen evidence reranking",
            graph_policy="same hybrid policy with verified topic and structural relationships",
            indexing="Qwen representations computed independently at ingest, charged to each arm",
        )
        for p in Path(__file__).parent.glob("scope_*.py"):
            m["code"][p.name] = sha256(p.read_bytes()).hexdigest()
        return m

    async def setup(self):
        verify_models()
        self.encoder = Encoder()
        self.reader, self.ranker, self.receipt = load_heads(self.checkpoint)
        self.answerer = FrozenQwen()

    async def index(self, doc):
        self.doc_id = None
        self.raw = None
        self.indexed = None
        self.links = []
        if self.graph is not None:
            await self.graph.close()
            self.graph = None
        if set(doc) != {"id", "text", "spans"}:
            raise ValueError("Only document ID, text and offsets are allowed")
        idx = PassageIndex(self.encoder, passages(doc))
        start = time.perf_counter()
        raw = self.answerer.encode(idx.texts)
        read_ms = (time.perf_counter() - start) * 1000
        start = time.perf_counter()
        ns = "ct_scope_" + self.build + "_" + source_key(str(doc["id"]) + doc["text"])[:16]
        graph = EvidenceGraph(ns, doc)
        try:
            result = await graph.ingest(doc)
            edges = await graph.links()
            wanted = {e.id: (e.from_entity, e.type, e.to_entity) for e in result.relations}
            actual = {e["id"]: (e["src"], e["kind"], e["dst"]) for e in edges}
            if (
                len(wanted) != len(result.relations)
                or len(actual) != len(edges)
                or wanted != actual
            ):
                raise RuntimeError("Unverified relationship snapshot")
        except BaseException:
            await graph.close()
            raise
        graph_ms = (time.perf_counter() - start) * 1000
        self.graph, self.links, self.indexed, self.raw = graph, edges, idx, raw
        self.doc_id = str(doc["id"])
        return {
            name: dict(cost_usd=0.0, elapsed_ms=elapsed + read_ms)
            for name, elapsed in (
                ("dense", idx.dense_ms),
                ("hybrid", idx.hybrid_ms),
                ("graph", idx.hybrid_ms + graph_ms),
            )
        }

    async def ask(self, doc_id, hypothesis, arm):
        if self.raw is None or self.doc_id is None or str(doc_id) != self.doc_id:
            raise ValueError("Wrong document scope")
        if arm not in {"graph", "hybrid", "dense"}:
            raise ValueError("Unknown retrieval method")
        t0 = time.perf_counter()
        claim = self.answerer.encode([hypothesis])
        t1 = time.perf_counter()
        idx = self.indexed
        if arm == "dense":
            selected, path, used = await idx.pack(hypothesis, "dense", None)
        else:
            order = idx.order(hypothesis, True)

            def relevance(allowed):
                return self.ranker.scores(self.ranker.passages(self.raw[allowed]), claim)[:, 0]

            selected, path, used = retrieve(
                hypothesis,
                idx.texts,
                idx.win,
                idx.lengths,
                order,
                self.links if arm == "graph" else (),
                relevance,
            )
        t2 = time.perf_counter()
        if not selected or used > CAP:
            raise ValueError("No valid evidence within budget")
        logits = self.reader.scores(self.reader.passages(self.raw[selected]), claim)
        label, cited = decide(selected, logits)
        if not set(cited).issubset(selected) or (label != "NotMentioned" and not cited):
            raise ValueError("Unbound citation")
        rendered = [hypothesis] + [idx.texts[i] for i in selected]
        # Length framing avoids ambiguities if the source contains a separator.
        digest = sha256()
        for text in rendered:
            data = text.encode()
            digest.update(len(data).to_bytes(8, "big"))
            digest.update(data)
        usage = dict(
            prompt_sha256=digest.hexdigest(),
            cost_usd=0.0,
            billing="local, no metered API charges",
            output_tokens=0,
            input_tokens=len(self.answerer.tokenizer.encode(hypothesis, add_special_tokens=False)),
            retrieval_ms=(t2 - t1) * 1000,
            claim_encoding_ms=(t1 - t0) * 1000,
            inference_ms=(time.perf_counter() - t2) * 1000,
        )
        return dict(
            label=label,
            retrieved=selected,
            cited=cited,
            path=path,
            source_tokens=used,
            cost_usd=0.0,
            attempts=[usage],
            error=None,
        )

    async def close(self):
        self.raw = None
        self.reader = self.ranker = None
        self.links = []
        await super().close()
