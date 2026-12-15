"""Train a shared citation-grounded Qwen head on the official training split."""

from __future__ import annotations

import numpy as np

from clausetrace.scope_reader import interact, standardize


def loss_and_grad(logits, gold, starts):
    """Each claim has one null state and two states per passage across that document.

    The citation loss distributes one unit of mass across the marked passages.
    The label loss marginalizes over the location of the supporting evidence.
    """
    sizes = np.diff(np.append(starts, len(logits)))
    top = np.maximum(0, np.maximum.reduceat(logits, starts, axis=0).max(axis=2))
    exp = np.exp(logits - np.repeat(top, sizes, axis=0)[:, :, None])
    mass = np.add.reduceat(exp, starts, axis=0)
    partition = np.exp(-top) + mass.sum(axis=2)
    targets = np.add.reduceat(gold, starts, axis=0)
    scale = 1 / (len(starts) * logits.shape[1])
    mix = 0.35
    log_mass = np.log(mass.clip(min=1e-30)) + top[:, :, None]
    value = (
        np.sum(np.log(partition) + top)
        - (1 - mix) * np.sum(logits * gold)
        - mix * np.sum(log_mass * targets)
    )
    coeff = 1 / partition[:, :, None] - mix * targets / mass.clip(min=1e-30)
    grad = exp * np.repeat(coeff, sizes, axis=0) - (1 - mix) * gold
    return value * scale, grad * scale


def fit(features, claims, lengths, gold, epochs=20, seed=70, callback=None):
    """Fit only text projections. Neither identifiers nor class priors are features."""
    rng = np.random.default_rng(seed)
    starts = np.cumsum(np.r_[0, lengths])
    if (
        len(features) != starts[-1]
        or gold.shape != (len(features), len(claims), gold.shape[-1])
        or gold.shape[-1] not in (1, 2)
    ):
        raise ValueError("Inconsistent training dimensions")
    weights = {}

    def prepare(a, key):
        mean = a.mean(axis=0, dtype=np.float32)
        std = a.std(axis=0, dtype=np.float32).clip(min=0.12)
        weights[key + "_mean"] = mean
        weights[key + "_std"] = std
        x = standardize(a, mean, std)
        return np.column_stack((x, np.ones(len(x), np.float32)))

    xp = prepare(features, "p")
    xq = prepare(claims, "q")
    width = 48
    classes = gold.shape[-1]
    params = {
        k: rng.normal(0, 0.50, (xp.shape[1], classes * width)).astype("f") for k in ("p", "q")
    }
    for v in params.values():
        v[-1] = 0
    params["bias"] = np.full(classes, -5.0, np.float32)
    m = {k: np.zeros_like(v) for k, v in params.items()}
    v = {k: np.zeros_like(u) for k, u in params.items()}
    weights.update(params)
    step = 0
    for epoch in range(1, epochs + 1):
        order = rng.permutation(len(lengths))
        loss = 0
        for lo in range(0, len(order), 32):
            ids = order[lo : lo + 32]
            rows = np.concatenate([np.arange(starts[i], starts[i + 1]) for i in ids])
            batch = xp[rows]
            cuts = np.cumsum(np.r_[0, np.asarray(lengths)[ids][:-1]])
            p = (batch @ params["p"]).reshape(len(rows), classes, width)
            q = (xq @ params["q"]).reshape(len(xq), classes, width)
            drop = (rng.random(p.shape, dtype=np.float32) >= 0.15) / np.float32(0.85)
            p = p * drop
            scores = interact(p, q, params["bias"])
            value, dz = loss_and_grad(scores, gold[rows], cuts)
            loss += value * len(ids)
            dp = np.stack([dz[:, :, k] @ q[:, k] for k in range(classes)], axis=1) * drop
            dq = np.stack([dz[:, :, k].T @ p[:, k] for k in range(classes)], axis=1)
            den = np.float32(np.sqrt(width))
            grad = {
                "p": batch.T @ dp.reshape(len(p), -1) / den,
                "q": xq.T @ dq.reshape(len(q), -1) / den,
                "bias": dz.sum(axis=(0, 1)),
            }
            step += 1
            rate = 0.007
            for key, z in params.items():
                g = grad[key]
                m[key] = 0.9 * m[key] + 0.1 * g
                v[key] = 0.999 * v[key] + 0.001 * g * g
                z -= rate * (
                    m[key] / (1 - 0.9**step) / (np.sqrt(v[key] / (1 - 0.999**step)) + 1e-8)
                    + 0.015 * z
                )
        if callback is not None:
            callback(epoch, loss / len(lengths), weights)
    return weights
