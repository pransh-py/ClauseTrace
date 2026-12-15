"""Synthetic public-reading cues only; no model, source download or graph service."""
from copy import deepcopy

import pytest

from clausetrace import terms


def refs(*items):
    return [{"section": section, "text": text} for section, text in items]


def contexts(dense=(0,), hybrid=(0,), graph=(0,), cited=(0,)):
    return {arm: {"ids": list(ids), "citation_ids": [i for i in cited if i in ids]}
            for arm, ids in (("dense", dense), ("hybrid", hybrid), ("graph", graph))}


def relation(source, target, path_span=None, kind="QUALIFIES"):
    return {"src": "span:" + str(source), "dst": "span:" + str(target), "kind": kind,
            "span": source if path_span is None else path_span}


def test_same_section_can_surface_a_cue_no_reader_received():
    source = refs((1, "Return the copies."), (1, "Unless retention is required."), (2, "Except for another matter."))
    assert terms.review_cues(source, contexts(), []) == [
        {"span": 1, "anchor": 0, "via": "same section", "cue": "Unless", "seen_by": []}
    ]


def test_exact_case_and_punctuation_are_preserved_in_the_first_phrase():
    source = refs((1, "A recorded rule."), (1, "Provided, however, that retention is permitted unless deleted."))
    result = terms.review_cues(source, contexts(), [])
    assert result[0]["cue"] == "Provided, however, that"
    assert result[0]["cue"] in source[1]["text"] and len(result) == 1


def test_distinct_anchor_is_preferred_even_when_cue_itself_is_cited():
    source = refs((1, "A recorded rule."), (1, "Except for backups."))
    result = terms.review_cues(source, contexts(dense=(0, 1), hybrid=(), graph=(), cited=(1,)), [])
    assert result == [{"span": 1, "anchor": 0, "via": "same section", "cue": "Except for", "seen_by": ["dense"]}]


def test_cited_anchor_precedes_a_nearer_uncited_passage():
    source = refs((1, "Cited rule."), (1, "Uncited detail."), (1, "Subject to the limits."))
    result = terms.review_cues(source, contexts(dense=(0, 1), cited=(0,)), [])
    assert result[0]["anchor"] == 0


def test_self_anchor_is_used_only_when_no_distinct_retrieved_anchor_exists():
    source = refs((1, "A rule."), (1, "Unless another rule applies."))
    result = terms.review_cues(source, contexts(dense=(1,), hybrid=(), graph=(), cited=(1,)), [])
    assert result[0]["anchor"] == result[0]["span"] == 1


def test_actual_qualifies_can_cross_sections_and_seen_by_is_retrieval_not_citation():
    source = refs((1, "Cited rule."), (1, "Uncited detail."), (2, "Notwithstanding the restriction."))
    readings = contexts(dense=(0, 2), hybrid=(0,), graph=(0, 2), cited=(0,))
    edge = relation(2, 0)
    result = terms.review_cues(source, readings, [edge, edge.copy()])
    assert result == [{"span": 2, "anchor": 0, "via": "QUALIFIES", "cue": "Notwithstanding", "seen_by": ["dense", "graph"]}]


def test_only_actual_qualifies_direction_may_create_a_graph_cue():
    source = refs((1, "Cited rule."), (2, "Unless another rule applies."))
    readings = contexts(graph=(0,))
    assert terms.review_cues(source, readings, [relation(0, 1)]) == []
    assert terms.review_cues(source, readings, [relation(1, 0, path_span=0, kind="REFERS_TO")]) == []


def test_other_relation_types_never_upgrade_same_section_to_graph():
    source = refs((1, "Cited rule."), (1, "Except for backups."))
    result = terms.review_cues(source, contexts(graph=(0, 1)), [relation(1, 0, kind="DEFINED_BY")])
    assert result[0]["via"] == "same section"


def test_graph_anchor_is_an_actual_endpoint_even_when_it_was_not_retrieved():
    source = refs((1, "Unselected base rule."), (2, "Unless restricted."))
    result = terms.review_cues(source, contexts(dense=(), hybrid=(), graph=(1,), cited=(1,)), [relation(1, 0)])
    assert result == [{"span": 1, "anchor": 0, "via": "QUALIFIES", "cue": "Unless", "seen_by": ["graph"]}]


@pytest.mark.parametrize("edge", (
    relation(1, 999), relation(999, 0, path_span=0), relation(-1, 0, path_span=0),
    relation(1, 1), relation(1, 0, path_span=999),
))
def test_invalid_or_unrelated_graph_rows_do_not_fabricate_links(edge):
    source = refs((1, "Cited rule."), (1, "Unless restricted."))
    result = terms.review_cues(source, contexts(graph=(0, 1)), [edge])
    assert result[0]["via"] == "same section" and result[0]["anchor"] == 0


def test_multiple_actual_edges_are_deduplicated_and_anchor_choice_is_order_independent():
    source = refs((1, "Cited rule."), (1, "Uncited rule."), (1, "Unless restricted."))
    readings = contexts(graph=(0, 1, 2), cited=(0,))
    edges = [relation(2, 1), relation(2, 0)]
    result = terms.review_cues(source, readings, edges)
    assert result == terms.review_cues(source, readings, list(reversed(edges)))
    assert len(result) == 1 and result[0]["anchor"] == 0 and result[0]["via"] == "QUALIFIES"


def test_no_substring_matches_and_no_cue_is_an_answer_correctness_claim():
    source = refs((1, "Exceptionally howeverish unlessness words."))
    assert terms.review_cues(source, contexts(), []) == []
    source[0]["text"] = "However, check this sentence."
    result = terms.review_cues(source, contexts(), [])
    assert set(result[0]) == {"span", "anchor", "via", "cue", "seen_by"}


def test_results_are_bounded_source_ordered_and_do_not_mutate_inputs():
    source = refs((1, "Cited rule."), *((1, "Unless synthetic rule " + str(i) + ".") for i in range(12)))
    readings, edges = contexts(), []
    original = deepcopy((source, readings, edges))
    result = terms.review_cues(source, readings, edges)
    assert len(result) == 8 and [row["span"] for row in result] == list(range(1, 9))
    assert (source, readings, edges) == original


@pytest.mark.asyncio
async def test_check_adds_cues_without_new_graph_or_model_calls_or_answer_changes():
    doc, source = terms.segment("1. **Duty**. Return the copies. Unless retention is required.", expected=1)
    calls = []

    class Engine:
        doc_id = doc["id"]

        @property
        def graph(self):
            raise AssertionError("No new graph access is allowed")

        async def ask(self, doc_id, statement, arm):
            calls.append((doc_id, statement, arm))
            ids = [0, 1] if arm == "graph" else [0]
            path = [{"span": 0, "via": "cosine" if arm == "dense" else "rrf", "rank": 1}]
            if arm == "graph":
                path.append({"span": 1, "via": "HydraDB", "edges": [
                    {"src": "span:1", "dst": "span:0", "kind": "QUALIFIES"}]})
            return {"label": "Entailment", "retrieved": ids, "cited": [0], "source_tokens": 5 * len(ids),
                    "path": path, "attempts": [{"retrieval_ms": 1.0, "inference_ms": 2.0}]}

    result = await terms.check(Engine(), "A synthetic statement", doc, source)
    assert calls == [(doc["id"], "A synthetic statement", arm) for arm in ("dense", "hybrid", "graph")]
    assert result["label"] == "Entailment" and result["citation_ids"] == [0]
    assert result["added"] == [1] and result["displaced"] == []
    assert result["review_cues"] == [{"span": 1, "anchor": 0, "via": "QUALIFIES", "cue": "Unless", "seen_by": ["graph"]}]


@pytest.mark.parametrize("words", ["to the extent legally permitted", "only if", "provided ("])
def test_qualifications_within_a_sentence(words):
    sample = refs((3, "An action is allowed "+words+" some conditions apply."))
    cue, = terms.review_cues(sample, contexts(), [])
    assert cue["cue"] == words.strip(" (")
