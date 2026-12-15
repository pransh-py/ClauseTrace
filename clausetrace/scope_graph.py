"""Build a bounded evidence neighborhood using source-scoped SelfGraph edges."""

from __future__ import annotations
from collections import defaultdict
import numpy as np
from .config import CAP
from .graph import concepts

CONNECTIONS = {"GOVERNED_BY", "QUALIFIES", "DEFINED_BY", "REFERS_TO"}


def traverse(texts, edges, seeds, question):
    """A topic can introduce a clause. Structural edges extend those entry points.

    Keep a trace for each source, even if an intermediate anchor won't fit into
    the reader budget. Link types are retrieval hints, not legal conclusions.
    """
    topics = concepts(question)
    neighbors = defaultdict(list)
    routes = {}

    def span(name):
        prefix, sep, value = name.partition(":")
        if prefix != "span" or not sep or not value.isdecimal() or int(value) >= len(texts):
            raise ValueError("Invalid scope in source graph")
        return int(value)

    for edge in edges:
        left = span(edge["src"])
        kind = edge["kind"]
        if kind == "MENTIONS":
            if edge["dst"] in {"topic:" + name for name in topics} and left not in seeds:
                routes.setdefault(left, [edge])
            continue
        if kind not in CONNECTIONS:
            raise ValueError("Unknown source link")
        right = span(edge["dst"])
        neighbors[left].append((right, edge))
        neighbors[right].append((left, edge))
    for origin in sorted(seeds | set(routes)):
        for target, edge in neighbors[origin]:
            if target not in seeds:
                route = [*routes.get(origin, []), edge]
                if target not in routes or len(route) < len(routes[target]):
                    routes[target] = route
    return routes, neighbors


def retrieve(question, texts, windows, lengths, order, edges, relevance):
    """The graph-disabled control runs the same candidate and packing code."""
    rank = {}
    for pos, k in enumerate(order, 1):
        for i in windows[k]:
            rank.setdefault(i, pos)
    seeds = set()
    for k in order:
        seeds.update(windows[k])
        if sum(lengths[i] for i in seeds) >= 2 * CAP:
            break
    routes, neighbors = traverse(texts, edges, seeds, question)
    allowed = sorted(seeds | set(routes))
    learned = relevance(allowed)
    if len(allowed) != len(learned) or not np.isfinite(learned).all():
        raise ValueError("Invalid retrieval score")
    base = {i: float(score) + 1 / rank[i] for i, score in zip(allowed, learned)}
    scores = dict(base)
    linked = {}
    for i in sorted(base, key=lambda j: -base[j])[:4]:
        for j, edge in neighbors.get(i, ()):
            if j not in base:
                continue
            # Keep the governing text of an item and its exceptions nearby.
            if edge["kind"] not in {"QUALIFIES", "GOVERNED_BY", "REFERS_TO"}:
                continue
            proposal = min(base[i] - 0.5, base[j] + 2.0)
            if proposal > scores[j]:
                scores[j] = proposal
                linked[j] = edge
    budget = CAP
    chosen = {}
    for i in sorted(allowed, key=lambda j: (-scores[j], rank[j], j)):
        if lengths[i] > budget:
            continue
        budget -= lengths[i]
        info = {"rank": rank[i], "relevance": round(base[i] - 1 / rank[i], 6), "via": "rrf"}
        if i in routes or i in linked:
            trace = routes.get(i, []).copy()
            if i in linked and linked[i] not in trace:
                trace.append(linked[i])
            info.update(via="HydraDB", edges=trace, expanded=i in routes)
        chosen[i] = dict(span=i, **info)
    ordered = sorted(chosen)
    return ordered, [chosen[i] for i in ordered], CAP - budget
