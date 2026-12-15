"""A single review's SelfGraph source and verified, source-backed HydraDB links."""

from __future__ import annotations

import asyncio
import re
from collections import defaultdict

from selfgraph import Extraction, HydraDBStore, SelfGraph, StoreError

from .agreements import _REFERENCE, describe, instructions
from .clause_versions import version_edges


class Extractor:
    def __init__(self, bundle):
        self.bundle = bundle
        self.text = "\n\n".join(d.text for d in bundle.docs)
        self.offsets = []
        pos = 0
        for d in bundle.docs:
            self.offsets.append(pos)
            pos += len(d.text) + 2
        self.reader = None
        self.ops = []
        self.sections = {}

    async def extract(self, document):
        if document.text != self.text:
            raise ValueError("Unexpected source")
        nodes = {}
        links = {}
        clauses = {c.id: c for c in self.bundle.clauses}

        def tag(key):
            return {"C": "clause", "D": "document", "S": "section"}[key[0]] + ":" + key.lower()

        def link(c, kind, dst):
            src = c.id
            for node in (src, dst):
                nodes[node] = dict(id=tag(node), name=node, type=tag(node).split(":")[0].title())
            base = self.offsets[c.doc]
            links[tag(src), kind, tag(dst)] = dict(
                from_entity=tag(src),
                type=kind,
                to_entity=tag(dst),
                evidence=[
                    dict(
                        source_id="bundle",
                        quote=c.text,
                        start_offset=base + c.start,
                        end_offset=base + c.end,
                    )
                ],
            )

        def section(key):
            return self.sections.setdefault(key, "S" + str(len(self.sections) + 1))

        definitions = {}
        for c in clauses.values():
            link(c, "FROM_DOCUMENT", f"D{c.doc}")
            if re.search(
                r"\b(?:notice|notify|notice[s]?|inform|report to|advise|notification)\b", c.text, re.I
            ):
                link(c, "MENTIONS_NOTICE", f"D{c.doc}")
            if re.search(
                r"\b(?:disclos\w*|shar(?:e|ing)\w*|furnish\w*|reveal\w*|divulg\w*)\b", c.text, re.I
            ):
                link(c, "MENTIONS_DISCLOSURE", f"D{c.doc}")
            if c.section:
                link(c, "IN_SECTION", section(c.section))
            for ref in _REFERENCE.finditer(c.text):
                if ref[1].lower() != c.section:
                    link(c, "REFERS_TO", section(ref[1].lower()))
            for m in re.finditer(
                r'[“"]([^”"\n]{2,60})[”"]\s+(?:shall\s+)?(?:means?|includes?)\b', c.text, re.I
            ):
                definitions.setdefault(m[1].casefold(), c.id)
        for c in clauses.values():
            n = 0
            for word, dst in definitions.items():
                if dst != c.id and word in c.text.casefold():
                    link(c, "USES_DEFINITION", dst)
                    n += 1
                    if n >= 4:
                        break
        prior = None
        for c in clauses.values():
            if (
                prior
                and c.doc == prior.doc
                and c.section == prior.section
                and re.match(
                    r"^[\s|\"“]*(?:however|except|unless|notwithstanding|provided|for the avoidance of doubt|this .{0,32}? (?:shall |does )?not apply|subject to)\b",
                    c.text,
                    re.I,
                )
            ):
                link(c, "QUALIFIES", prior.id)
            prior = c
        self.ops = instructions(self.bundle)
        for op in self.ops:
            anchor = clauses[op["instruction"]]
            link(
                anchor,
                op["kind"].upper(),
                "D0" if op["kind"] == "supplements" else section(op["target"]),
            )
            if op.get("directive"):
                link(anchor, "AUTHORIZED_BY", op["directive"])
            if op["kind"] == "renumbers":
                link(anchor, "RENUMBERED_TO", section(op["destination"]))
            if op["kind"] == "review" and not op["target"]:
                from .contract_reader import ContractReader

                if self.reader is None:
                    self.reader = ContractReader(self.bundle)
                text = " ".join(clauses[k].text for k in op["passages"])
                guess = self.reader.suggest(text, [c for c in clauses.values() if c.doc == 0])
                if guess:
                    link(anchor, "POSSIBLY_MODIFIES", guess)
            for cid in op["passages"][1:]:
                link(clauses[cid], "CONTINUES", anchor.id)
        self.date_basis = [(d.effective, d.basis) for d in self.bundle.docs]
        versions = describe(self.bundle, "9999-12-31", self.ops)
        for src, kind, dst in version_edges(versions["changes"]):
            link(clauses[src], kind, dst)
        self.expected = set(links)
        return Extraction(entities=list(nodes.values()), relations=list(links.values()))


class ContractGraph:
    namespace = "review"

    def __init__(self, connection, bundle, namespace=namespace):
        self.namespace = namespace
        self.bundle = bundle
        self.extractor = Extractor(bundle)
        uri, key = connection
        self.graph = SelfGraph(
            HydraDBStore(uri, auth=key), namespace=namespace, extractor=self.extractor
        )

    async def build(self):
        for attempt in range(30):
            try:
                await self.graph.initialize()
                break
            except StoreError:
                if attempt == 29:
                    raise
                await asyncio.sleep(0.25)
        result = await self.graph.insert.text(self.extractor.text, source_id="bundle")
        if not result.source_version or len(result.relations) != len(self.extractor.expected):
            raise RuntimeError("Incomplete graph")
        self.ids = {r.id: (r.from_entity, r.type, r.to_entity) for r in result.relations}

    async def snapshot(self, as_of=None, excluded=()):
        result = await self.graph.run_cypher(
            "MATCH (a:Entity)-[r:RELATES]->(b:Entity) "
            "WHERE a.ns = $n AND r.ns = $n AND b.ns = $n AND r.is_current = true "
            "RETURN r.sid AS id, a.sid AS src, r.etype AS kind, b.sid AS dst",
            {"n": self.namespace},
        )
        edges = {r["id"]: (r["src"], r["kind"], r["dst"]) for r in result.rows}
        if (
            edges != self.ids
            or set(edges.values()) != self.extractor.expected
            or len(edges) != len(result.rows)
        ):
            raise RuntimeError("Evidence snapshot changed")
        edges = {
            k: (a.split(":")[1].upper(), r, b.split(":")[1].upper()) for k, (a, r, b) in edges.items()
        }
        sections = {sid: sec for sec, sid in self.extractor.sections.items()}
        intents = {(op["instruction"], op["kind"], op["target"]): op for op in self.extractor.ops}
        guesses = {}
        qualifiers = defaultdict(list)
        moves = defaultdict(set)
        groups = defaultdict(list)
        ops = []
        for a, kind, b in edges.values():
            if kind == "QUALIFIES":
                qualifiers[b].append(a)
                qualifiers[a].append(b)
            elif kind == "RENUMBERED_TO":
                moves[a].add(sections[b])
            elif kind == "SUPPLEMENTS" and b == "D0":
                ops.append(dict(intents[a, "supplements", ""]))
            elif kind == "POSSIBLY_MODIFIES":
                guesses[a] = b
            elif kind == "CONTINUES":
                groups[b].append(a)
            elif kind.lower() in ("adds", "removes", "modifies", "replaces", "renumbers", "review"):
                op = intents[a, kind.lower(), sections[b]]
                ops.append(dict(op, target=sections[b], kind=kind.lower()))
        for op in ops:
            head = op["instruction"]
            if op["kind"] == "renumbers" and op["destination"] not in moves[head]:
                raise RuntimeError("Missing renumbering destination")
            op["passages"] = [head, *sorted(groups[head], key=lambda k: int(k[1:]))]
        ops.sort(key=lambda op: (int(op["instruction"][1:]), op["target"]))
        if excluded:
            ops = [op for op in ops if op["doc"] not in excluded]
        state = describe(self.bundle, as_of, ops)
        state["excluded"] = sorted(excluded)
        if excluded:
            for clause in state["clauses"]:
                if clause["doc"] in excluded:
                    clause["status"] = "excluded"
        # The graph records the source chronology. User date corrections re-project
        # the validated instructions and must never inherit an obsolete edge.
        stored = set(edges.values())
        required = set(version_edges(state["changes"]))
        dates = [(d.effective, d.basis) for d in self.bundle.docs]
        if not excluded and dates == self.extractor.date_basis and not required.issubset(stored):
            raise RuntimeError("Version snapshot changed")
        state["version_edges"] = [
            dict(src=a, kind=kind, dst=b, source="graph" if (a, kind, b) in stored else ("comparison" if excluded else "date override"))
            for a, kind, b in sorted(required)
        ]
        for ch in state["changes"]:
            if ch["status"] == "review" and ch["instruction"] in guesses:
                ch["candidate"] = guesses[ch["instruction"]]
        state["relationships"] = len(edges)
        for key, rel in [("notices", "MENTIONS_NOTICE"), ("disclosures", "MENTIONS_DISCLOSURE")]:
            members = {a for a, r, b in edges.values() if r == rel}
            state[key] = [
                c["id"]
                for c in state["clauses"]
                if c["status"] == "active" and c["id"] in members and c.get("live_text", c["text"])
            ]
        # Resolve references to the applicable version rather than an obsolete paragraph.
        active = defaultdict(list)
        for c in state["clauses"]:
            if c["status"] == "active":
                active[c.get("scope", c["section"])].append(c["id"])
        current = {c["id"] for c in state["clauses"] if c["status"] in ("active", "removed", "review")}
        supplemental = {c["id"]: c["doc"] for c in state["clauses"] if c.get("supplement")}
        refs = defaultdict(list)
        # Retain the untruncated reference targets for impact traversal. A
        # definition that was replaced must first be followed to its successor.
        dependencies = defaultdict(set)
        for src, kind, dst in sorted(edges.values()):
            if kind == "REFERS_TO":
                scope = sections[dst]
                if src in supplemental:
                    scope = f"document-{supplemental[src]}.{scope}"
                targets = active.get(scope, [])
                refs[src].extend(targets[:3])
                dependencies[src].update(targets)
            elif kind == "USES_DEFINITION":
                refs[src].append(dst)
                dependencies[src].add(dst)
        for c in state["clauses"]:
            c["dependencies"] = sorted(dependencies[c["id"]])
            c["qualifiers"] = sorted(set(qualifiers[c["id"]]) & current)
            c["references"] = [key for key in dict.fromkeys(refs[c["id"]]) if key in current]
        return state

    async def close(self):
        await self.graph.close()
