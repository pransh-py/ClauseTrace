"""Independent, causal Qwen sentence features. No neighboring clauses enter the representation."""

from __future__ import annotations
import numpy as np


class FrozenQwen:
    def __init__(self):
        import mlx.core as mx
        from mlx_lm import load
        from clausetrace.config import MODELS

        mx.set_cache_limit(256 * 1024**2)
        self.model, self.tokenizer = load(str(MODELS / "qwen"))

    def encode(self, texts):
        import mlx.core as mx
        from mlx_lm.models.base import create_attention_mask

        tokens = [
            self.tokenizer.encode(t, add_special_tokens=False) or [self.tokenizer.eos_token_id]
            for t in texts
        ]
        order = sorted(range(len(tokens)), key=lambda j: len(tokens[j]))
        out = np.empty((len(order), 3, 2048), np.float16)
        i = 0
        while i < len(order):
            end = i + 1
            while (
                end < len(order)
                and end - i < 64
                and len(tokens[order[end]]) * (end - i + 1) <= 1024
            ):
                end += 1
            ids = order[i:end]
            seqs = [tokens[j] for j in ids]
            length = len(seqs[-1])
            if length > 4096:
                raise ValueError("Split candidate spans longer than 4096 tokens")
            x = mx.array([t + [0] * (length - len(t)) for t in seqs])
            sizes = mx.array([len(t) for t in seqs])[:, None, None]
            pos = mx.arange(length)[None, :, None]
            keep = pos < sizes
            trunk = self.model.model
            h = trunk.embed_tokens(x)
            mask = create_attention_mask(h, None)
            parts = []
            for k, layer in enumerate(trunk.layers, 1):
                h = layer(h, mask, None)
                if k in (14, 22, 28):
                    view = trunk.norm(h) if k == 28 else mx.fast.rms_norm(h, None, 1e-6)
                    valid = keep if k != 22 else keep & (pos >= sizes - 5)
                    v = (view.astype(mx.float32) * valid).sum(1)
                    parts.append(mx.fast.rms_norm(v, None, 1e-6))
            out[ids] = np.array(mx.stack(parts, axis=1).astype(mx.float16))
            i = end
        return out


def standardize(features, center, scale):
    """Use only training moments and the current isolated sequence."""
    norm = (features.astype(np.float32) - center) / scale
    x = np.clip(norm, -5, 5).reshape(len(features), -1)
    return x / np.maximum(1e-6, np.linalg.norm(x, axis=1, keepdims=True))


def project(features, center, scale, weights, outputs=2):
    x = standardize(features, center, scale)
    return (x @ weights[:-1] + weights[-1]).reshape(len(x), outputs, -1)


def interact(passages, claims, bias):
    """Shared bilinear compatibility of each passage with each textual claim."""
    z = np.stack([passages[:, k] @ claims[:, k].T for k in range(passages.shape[1])], axis=2)
    return z / np.float32(np.sqrt(passages.shape[-1])) + bias


def decide(selected, logits):
    """Marginalize citation location, including a separate null outcome."""
    if logits.shape != (len(selected), 2) or not np.isfinite(logits).all():
        raise ValueError("Invalid evidence scores")
    if not selected:
        return "NotMentioned", []
    mx = max(0.0, float(logits.max()))
    mass = np.exp(logits - mx).sum(axis=0)
    label = int(mass.argmax())
    if mass[label] <= np.exp(-mx):
        return "NotMentioned", []
    values = logits[:, label]
    order = np.argsort(-values, kind="stable")
    cited = [selected[order[0]]]
    for j in order[1:3]:
        if values[j] >= max(0, values[order[0]] - 1.5):
            cited.append(selected[j])
    return ("Entailment", "Contradiction")[label], cited


class Head:
    """A trainable interaction between text vectors, with no encoded question IDs."""

    def __init__(self, params):
        expected = {"p", "q", "p_mean", "q_mean", "p_std", "q_std", "bias"}
        if set(params) != expected or not all(np.isfinite(a).all() for a in params.values()):
            raise ValueError("Unexpected interaction weights")
        self.w = params
        self.outputs = len(params["bias"])
        if self.outputs not in {1, 2} or params["p"].shape != params["q"].shape:
            raise ValueError("Invalid head")
        for key in ("p", "q"):
            stats = params[key + "_std"]
            if (
                np.any(stats <= 0)
                or stats.shape != params[key + "_mean"].shape
                or params[key].shape[0] != stats.size + 1
            ):
                raise ValueError("Inconsistent projection shape")

    def passages(self, raw):
        return project(raw, self.w["p_mean"], self.w["p_std"], self.w["p"], self.outputs)

    def scores(self, selected, claim):
        if len(claim) != 1:
            raise ValueError("Pass one claim")
        q = project(claim, self.w["q_mean"], self.w["q_std"], self.w["q"], self.outputs)
        return interact(selected, q, self.w["bias"])[:, 0]


def load_heads(path):
    """Import only numerical parameters. Never deserialize pickled objects."""
    import hashlib
    import json
    from pathlib import Path

    path = Path(path)
    raw = path.read_bytes()
    meta = json.loads(path.with_suffix(".json").read_text())
    if meta["sha256"] != hashlib.sha256(raw).hexdigest() or meta["split"] != "train":
        raise ValueError("Unverified checkpoint")
    from io import BytesIO

    with np.load(BytesIO(raw), allow_pickle=False) as archive:
        if any(not k.startswith(("reader_", "rank_")) for k in archive.files):
            raise ValueError("Unexpected checkpoint content")
        heads = [
            Head({k[len(prefix) :]: archive[k] for k in archive.files if k.startswith(prefix)})
            for prefix in ("reader_", "rank_")
        ]
    if [h.outputs for h in heads] != [2, 1]:
        raise ValueError("Wrong checkpoint roles")
    return *heads, meta
