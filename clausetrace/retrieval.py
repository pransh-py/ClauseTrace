"""One passage policy across dense, lexical and graph-assisted retrieval."""
from __future__ import annotations
from collections import Counter, defaultdict
import math
import re
import time

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from .config import MODELS, WINDOW, CAP
from .graph import concepts

PREFIX = "Represent this sentence for searching relevant passages: "


def words(text):
    return re.findall(r"[a-z0-9]+", text.casefold())


class Encoder:
    def __init__(self):
        path = MODELS / "bge"
        self.count = Tokenizer.from_file(str(path / "tokenizer.json"))
        self.tok = Tokenizer.from_file(str(path / "tokenizer.json"))
        self.tok.enable_padding()
        self.tok.enable_truncation(max_length=512)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 4
        self.model = ort.InferenceSession(str(path / "model.onnx"), opts, providers=["CPUExecutionProvider"])

    def encode(self, texts):
        output = []
        for i in range(0, len(texts), 24):
            tokens = self.tok.encode_batch(texts[i:i+24])
            inputs = {k: np.array([getattr(t, a) for t in tokens], dtype=np.int64)
                      for k, a in [("input_ids", "ids"), ("attention_mask", "attention_mask"),
                                   ("token_type_ids", "type_ids")]}
            v = self.model.run(["last_hidden_state"], inputs)[0][:, 0, :]
            output.append(v / np.maximum(1e-9, np.linalg.norm(v, axis=1, keepdims=True)))
        return np.concatenate(output)


def windows(lengths):
    i = 0
    while i < len(lengths):
        j, size = i+1, lengths[i]
        while j < len(lengths) and size + lengths[j] <= WINDOW:
            size += lengths[j]
            j += 1
        yield list(range(i, j))
        if j == len(lengths):
            break
        i = max(i + 1, j - 1)


class PassageIndex:
    def __init__(self, encoder, texts):
        start = time.perf_counter()
        self.encoder, self.texts = encoder, texts
        self.lengths = [len(t.ids) for t in encoder.count.encode_batch(texts, add_special_tokens=False)]
        self.win = list(windows(self.lengths))
        corpus = [" ".join(texts[i] for i in w) for w in self.win]
        self.vec = encoder.encode(corpus)
        self.dense_ms = (time.perf_counter()-start)*1000
        self.tf = [Counter(words(p)) for p in corpus]
        self.df = Counter(k for row in self.tf for k in row)
        self.sizes = [sum(f.values()) for f in self.tf]
        self.avg = max(1, sum(self.sizes) / len(corpus))
        self.hybrid_ms = (time.perf_counter()-start)*1000

    def order(self, query, hybrid):
        q = self.encoder.encode([PREFIX + query])[0]
        dot = self.vec @ q
        dense = sorted(range(len(dot)), key=lambda k: -dot[k])
        if not hybrid:
            return dense
        terms = sorted(set(words(query)))
        n = len(dense)
        bm = [
            sum(math.log(1+(n-self.df[w]+0.5)/(self.df[w]+0.5))*2.5*row[w] /
                (row[w]+1.5*(0.25+0.75*size/self.avg)) for w in terms if row[w])
            for row, size in zip(self.tf, self.sizes)]
        lexical = sorted(range(n), key=lambda k: -bm[k])
        return sorted(dense, key=lambda i: -(1/(61+dense.index(i)) + 1/(61+lexical.index(i))))

    async def expand(self, query, order, graph):
        # Entry via concepts catches obligations whose clauses are absent from the initial hits.
        seeds = set(self.win[order[0]])
        if len(order) > 1:
            seeds.update(self.win[order[1]])
        keys = concepts(query)
        edges = await graph.links(seeds, keys)
        candidates = defaultdict(list)
        for e in edges:
            start = int(e["src"].split(":")[1])
            dest = e["dst"]
            if dest.startswith("topic:"):
                if dest[6:] in keys:
                    candidates[start].append(e)
            else:
                end = int(dest[5:])
                if start in seeds:
                    candidates[end].append(e)
                if end in seeds:
                    candidates[start].append(e)
        # Prefer the clauses connected to both an initial hit and a queried concept.
        ranks = {}
        for rank, k in enumerate(order):
            for i in self.win[k]:
                ranks.setdefault(i, rank)
        def priority(i):
            es = candidates[i]
            structural = [e for e in es if e["kind"] != "MENTIONS"]
            topics = sum(1 for e in es if e["kind"] == "MENTIONS")
            score = 1.6 * min(len(structural), 1) + topics + 1/(1+ranks[i])
            return -score, i
        return [(i,candidates[i]) for i in sorted(candidates, key=priority)
                if i not in self.win[order[0]] and self.lengths[i] > 1][:6]

    async def pack(self, question, arm, graph):
        if arm not in ("dense", "hybrid", "graph"):
            raise ValueError("Unknown arm")
        order = self.order(question, arm != "dense")
        extra = await self.expand(question, order, graph) if arm == "graph" else []
        path = {}
        remaining = CAP

        def add(ids, evidence):
            nonlocal remaining
            missing = [i for i in ids if i not in path]
            size = sum(self.lengths[i] for i in missing)
            if size <= remaining:
                remaining -= size
                for i in missing:
                    path[i] = {"span": i, **evidence}

        ranking = "cosine" if arm == "dense" else "rrf"
        for rank, k in enumerate(order):
            window = self.win[k]
            add(window, {"via":ranking,"rank": rank+1})
            if arm != "dense" and rank < 2:
                for i in range(window[0]-1, max(-1,window[0]-9),-1):
                    if self.texts[i].rstrip().endswith(":"):
                        add([i], {"via":"list introduction","child":window[0]})
                        break
                if rank == 0:
                    for i, edges in extra:
                        if remaining < CAP//2:
                            break
                        add([i], {"via":"HydraDB","edges":edges})
        for rank,k in enumerate(order):
            for i in self.win[k]:
                add([i], {"via":ranking,"rank":rank+1})
        selected = sorted(path)
        return selected, [path[i] for i in selected], CAP-remaining
