"""Evidence reader invariants. Tests require no weights, private data or GPU."""

import numpy as np
import pytest

from benchmark.evidence.fit import loss_and_grad
from clausetrace.scope_reader import decide, standardize


def test_grounded_veto_and_empty_evidence():
    # A source has to beat an explicit option to withhold a conclusion.
    assert decide([3, 8], np.array([[-12, -11], [-10, -12]])) == ("NotMentioned", [])
    assert decide([], np.empty((0, 2))) == ("NotMentioned", [])
    assert decide([3, 8], np.array([[-4, -9], [-2, 5]])) == ("Contradiction", [8])
    assert decide([3, 8], np.array([[10, -1], [-2, 3]])) == ("Entailment", [3])
    with pytest.raises(ValueError):
        decide([1], np.array([[np.inf, -1]]))
    with pytest.raises(ValueError):
        decide([1], np.array([[3, -1], [4, 5]]))


def test_independent_source_projection():
    rng = np.random.default_rng(10)
    data = rng.normal(size=(5, 3, 64)).astype("f")
    center = np.zeros((3, 64))
    scale = np.ones((3, 64))
    alone = standardize(data[[1]], center, scale)
    batch = standardize(data, center, scale)
    assert np.allclose(alone[0], batch[1])


def test_joint_derivative_matches_numeric_gradient():
    # Two unrelated files. One has multiple sources, and one is silent.
    z = np.random.default_rng(8).normal(size=(4, 2, 2))
    gold = np.zeros_like(z)
    gold[:2, 0, 1] = 0.5
    gold[3, 1, 0] = 1
    starts = np.array([0, 3])
    value, deriv = loss_and_grad(z, gold, starts)
    assert value > 0
    for i in np.ndindex(z.shape):
        perturbed = z.copy()
        perturbed[i] += 1e-6
        estimate = (loss_and_grad(perturbed, gold, starts)[0] - value) / 1e-6
        assert deriv[i] == pytest.approx(estimate, abs=1e-6)


def test_document_denominators_never_mix():
    scores = np.full((5, 1, 2), -11.0)
    scores[0, 0, 0] = 9
    labels = np.zeros_like(scores)
    labels[0, 0, 0] = 1
    loss, _ = loss_and_grad(scores, labels, np.array([0, 2]))
    assert loss < 0.001


def test_both_arms_rank_equally_until_a_real_connection_is_present():
    from clausetrace.scope_graph import retrieve

    texts = ["Record use requires written permission." for _ in range(25)]
    windows = [[i] for i in range(25)]
    ranking = list(range(25))
    lengths = [150] * 25
    relevances = np.full(25, -8.0)
    relevances[0] = 0.0
    relevances[24] = 3.0
    link = dict(kind="QUALIFIES", src="span:24", dst="span:0", id="edge")

    def result(edges):
        return retrieve(
            "May I use records?",
            texts,
            windows,
            lengths,
            ranking,
            edges,
            lambda allowed: relevances[allowed],
        )

    raw = result([])
    selected, path, tokens = result([link])
    assert 24 not in raw[0] and 24 in selected and 0 in selected
    assert tokens <= 800 and path[selected.index(24)]["edges"] == [link]
    assert result([dict(link, src="span:24", dst="span:23")]) == raw


def test_unrelated_concept_is_not_an_entry_point():
    from clausetrace.scope_graph import retrieve

    texts = ["records"] * 18
    anchor = dict(kind="MENTIONS", src="span:17", dst="topic:retention", id="id")

    def pack(q):
        return retrieve(
            q,
            texts,
            [[i] for i in range(18)],
            [120] * 18,
            list(range(18)),
            [anchor],
            lambda ids: np.asarray(ids, float),
        )

    assert 17 in pack("Can a copy be retained?")[0]
    assert 17 not in pack("What duties apply to staff?")[0]


def test_local_budget_and_scope_fail_closed():
    from clausetrace.scope_graph import retrieve

    link = dict(kind="QUALIFIES", src="span:3", dst="span:0", id="bad")
    with pytest.raises(ValueError):
        retrieve("Claim", ["a"], [[0]], [100], [0], [link], lambda x: np.zeros(len(x)))


def test_malformed_train_data_cannot_fit(tmp_path):
    from benchmark.evidence.train import training_data

    p = tmp_path / "train.json"
    p.write_text('{"labels":{},"documents":[]}')
    with pytest.raises(ValueError, match="pinned|hash|size"):
        training_data(p)


def test_anonymous_projection_head_sees_no_source_identifiers():
    from clausetrace.scope_reader import Head

    params = dict(
        p_mean=np.zeros((3, 4)),
        q_mean=np.zeros((3, 4)),
        p_std=np.ones((3, 4)),
        q_std=np.ones((3, 4)),
        p=np.zeros((13, 4)),
        q=np.zeros((13, 4)),
        bias=np.zeros(2),
    )
    model = Head(params)
    features = np.random.default_rng(7).normal(size=(4, 3, 4))
    logits = model.scores(model.passages(features), features[:1])
    assert logits.shape == (4, 2) and not logits.any()
    with pytest.raises(ValueError):
        Head({**params, "answers": np.ones(1)})


def test_campaign_refuses_incomplete_official_data():
    from benchmark.evidence.protocol import validate_preparation

    with pytest.raises(ValueError):
        validate_preparation(
            dict(split="test", documents=122, expected_questions=2074, limit_docs=122)
        )


def test_reader_score_is_invariant_to_nonselected_content():
    from clausetrace.scope_reader import Head

    rng = np.random.default_rng(1234)
    params = dict(
        p_mean=np.zeros((3, 4)),
        q_mean=np.zeros((3, 4)),
        p_std=np.ones((3, 4)),
        q_std=np.ones((3, 4)),
        p=rng.normal(size=(13, 4)),
        q=rng.normal(size=(13, 4)),
        bias=np.zeros(2),
    )
    model = Head(params)
    x = rng.normal(size=(12, 3, 4))
    claim = rng.normal(size=(1, 3, 4))
    v = model.scores(model.passages(x)[[1, 6]], claim)
    x[[0, 2, 3, 4, 5, 7]] = 10
    assert np.allclose(v, model.scores(model.passages(x)[[1, 6]], claim))


def test_corrupted_hydra_snapshot_cannot_support_a_claim(tmp_path, monkeypatch):
    import asyncio
    from types import SimpleNamespace
    import clausetrace.scope_engine as module

    closed = []

    class FakeGraph:
        def __init__(self, namespace, doc):
            pass

        async def ingest(self, doc):
            edge = SimpleNamespace(
                id="link", from_entity="span:0", to_entity="span:1", type="REFERS_TO"
            )
            return SimpleNamespace(relations=[edge])

        async def links(self):
            return [{"id": "link", "src": "span:0", "dst": "span:1", "kind": "QUALIFIES"}]

        async def close(self):
            closed.append(True)

    monkeypatch.setattr(module, "EvidenceGraph", FakeGraph)
    monkeypatch.setattr(module, "PassageIndex", lambda _, texts: SimpleNamespace(texts=texts))
    engine = module.ScopeEngine(tmp_path, tmp_path / "unneeded")
    engine.answerer = SimpleNamespace(encode=lambda _: np.zeros((2, 3, 4)))
    doc = dict(id="local", text="abcd", spans=[[0, 2], [2, 4]])
    with pytest.raises(ValueError, match="Only document"):
        asyncio.run(engine.index({**doc, "labels": []}))
    with pytest.raises(RuntimeError, match="Unverified relationship snapshot"):
        asyncio.run(engine.index(doc))
    assert closed == [True]
    with pytest.raises(ValueError, match="scope"):
        asyncio.run(engine.ask("local", "claim", "graph"))


def test_checkpoint_receipt_and_archive_both_required(tmp_path):
    import json
    from clausetrace.scope_reader import load_heads
    from benchmark.common import file_hash

    p = tmp_path / "head.npz"
    np.savez(p, lookup=np.array([2]))
    for split, digest in [("test", file_hash(p)), ("train", "0" * 64), ("train", file_hash(p))]:
        p.with_suffix(".json").write_text(json.dumps(dict(split=split, sha256=digest)))
        with pytest.raises(ValueError, match="checkpoint"):
            load_heads(p)
