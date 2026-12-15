"""Source-bound graph construction through the SelfGraph extractor protocol."""
from __future__ import annotations

import hashlib
import re
from collections import Counter
from selfgraph import SelfGraph, HydraDBStore, Extraction, NERExtractor

from .config import GRAPH_PORT, HOME

# General NDA vocabulary used symmetrically to index text and locate query concepts.
CONCEPTS = {
    "share": r"disclos\w*|divulg\w*|reveal\w*|shar(?:e|ing)\w*|furnish\w*|mak\w* available",
    "thirdparty": r"third[- ]part\w*|outsid\w*|other person\w*",
    "representative": r"representatives?|agents?|advis[oe]rs?|consultants?",
    "staff": r"employ(?:ee|ees|ment)|personnel|officers?|directors?|staff",
    "lender": r"lenders?|financing sources?",
    "purchaser": r"purchasers?|buyers?",
    "closing": r"clos(?:e|ed|ing)|complet(?:e|ed|ion) (?:the |of the )?sale",
    "consent": r"consent\w*|authori[sz]\w*|approv\w*|permission",
    "purpose": r"purposes?|evaluat\w*|need[- ]to[- ]know|participat\w*",
    "exception": r"unless|except\w*|notwithstanding|provided (?:that|however)|subject to|other than",
    "duration": r"expir\w*|terminat\w*|duration|period|years?|months?",
    "continuation": r"surviv\w*|remain\w*|continu\w*|thereafter|ongoing|perpetu\w*",
    "disposal": r"return\w*|destroy\w*|destruction|delet\w*|eras\w*",
    "retention": r"retain\w*|retention|archiv\w*|backup\w*|back-up\w*|cop(?:y|ies)",
    "notice": r"notif\w*|notice\w*|inform(?:ed|ing)?|advise",
    "compulsion": r"compel\w*|subpoena\w*|law|court|legal\w*|regulat\w*",
    "solicitation": r"solicit\w*|recruit\w*|hir(?:e|ing)\w*|induc\w*",
    "intellectualproperty": r"patent\w*|intellectual property|licen[cs]\w*|rights?|ownership|copyright\w*",
    "engineering": r"reverse[- ]engineer\w*|disassembl\w*|decompil\w*|analy[zs]\w*",
    "development": r"independent\w*|develop\w*|similar|compet\w*|acquir\w*",
    "format": r"oral\w*|written|visual\w*|mark(?:ed|ing)|designat\w*|tangible",
    "scope": r"technical|financial|commercial|business|non[- ]technical",
    "publicity": r"negotiat\w*|discussion\w*|existence|fact that|announc\w*|publicity",
    "use": r"use\w*|utili[zs]\w*|exploit\w*",
}
_PATTERNS = {k: re.compile(r"\b(?:" + v + r")\b", re.I) for k, v in CONCEPTS.items()}
_DEFINITION = re.compile(r'[“"]([^”"\n]{2,65})[”"]\s*(?:shall\s+)?(?:means?|includes?|refers? to)', re.I)
_SECTION = re.compile(r"^\s*(?:section\s+)?(\d+(?:\.\d+)*)(?:[.)]|\s)", re.I)
_REFERENCE = re.compile(r"\b(?:section|paragraph|clause)\s+(\d+(?:\.\d+)*)", re.I)


def concepts(text):
    return {k for k, pattern in _PATTERNS.items() if pattern.search(text)}


def source_key(text):
    return hashlib.sha256(text.encode()).hexdigest()


def passages(doc):
    text, spans = doc["text"], doc["spans"]
    if not spans or any(not 0 <= a < b <= len(text) for a, b in spans):
        raise ValueError("Invalid source range")
    return [text[a:b] for a, b in spans]


class ClauseExtractor:
    """Extend SelfGraph's local NER with section, definition and clause relations."""

    def __init__(self, doc):
        self.doc = doc

    async def extract(self, document):
        if self.doc is None or document.text != self.doc["text"]:
            raise ValueError("Extractor received a different source")
        texts = passages(self.doc)
        auto = await NERExtractor("regex").extract(document)
        names = Counter(e.name for e in auto.entities if 4 < len(e.name) < 55)
        # Common named entities make useful definition targets even without quotation marks.
        definitions = {}
        sections = {}
        for i, text in enumerate(texts):
            for match in _DEFINITION.finditer(text):
                definitions.setdefault(match[1].casefold(), i)
            if section := _SECTION.match(text):
                sections.setdefault(section[1], i)
        for name in sorted(names):
            for i, text in enumerate(texts):
                if re.search(re.escape(name) + r"\s+(?:shall\s+)?(?:means?|refers? to)\b", text):
                    definitions.setdefault(name.casefold(), i)
                    break

        nodes, edges = {}, {}

        def node(tag, key):
            identifier = f"{tag}:{key}"
            nodes[identifier] = dict(id=identifier, name=f"{tag} {key}", type=tag.title())
            return identifier

        def link(i, kind, other):
            source = node("span", str(i))
            if source == other:
                return
            a, b = self.doc["spans"][i]
            edges[source, kind, other] = dict(
                from_entity=source, type=kind, to_entity=other,
                properties=dict(span=i, start=a, end=b),
                evidence=[dict(source_id=str(self.doc["id"]), start_offset=a, end_offset=b, quote=texts[i])],
            )

        for i, text in enumerate(texts):
            for key in sorted(concepts(text)):
                link(i, "MENTIONS", node("topic", key))
            for term, j in definitions.items():
                if term in text.casefold() and j != i:
                    link(i, "DEFINED_BY", node("span", str(j)))
            for ref in _REFERENCE.findall(text):
                if ref in sections:
                    link(i, "REFERS_TO", node("span", str(sections[ref])))
            if i and ("exception" in concepts(text) or re.match(r"^\s*(?:however|but\b)", text, re.I)):
                link(i, "QUALIFIES", node("span", str(i - 1)))
            for j in range(i - 1, max(-1, i - 10), -1):
                if texts[j].strip().endswith(":"):
                    link(i, "GOVERNED_BY", node("span", str(j)))
                    break
                if texts[j].rstrip().endswith(".") and not re.match(r"^\s*\(?[\divxabc]+[.)]", text, re.I):
                    break
        return Extraction(entities=list(nodes.values()), relations=list(edges.values()))


class EvidenceGraph:
    def __init__(self, namespace, doc=None):
        self.ns = namespace
        store = HydraDBStore(f"bolt://127.0.0.1:{GRAPH_PORT}", auth=(HOME / "graph-token").read_text().strip())
        self.graph = SelfGraph(store=store, namespace=namespace, extractor=ClauseExtractor(doc))

    async def ingest(self, doc):
        await self.graph.initialize()
        result = await self.graph.insert.text(doc["text"], source_id=str(doc["id"]))
        if not result.source_version:
            raise RuntimeError("Source was not persisted")
        return result

    async def links(self, seeds=None, topics=None):
        # Both endpoints and the relationship must belong to this immutable snapshot.
        clause = ""
        params = {"scope": self.ns}
        if seeds is not None:
            clause = " AND (a.sid IN $seeds OR b.sid IN $targets)"
            ids = [f"span:{i}" for i in sorted(seeds)]
            params.update(seeds=ids, targets=ids + [f"topic:{v}" for v in sorted(topics or ())])
        result = await self.graph.run_cypher(
            "MATCH (a:Entity)-[r:RELATES]->(b:Entity) "
            "WHERE a.ns = $scope AND b.ns = $scope AND r.ns = $scope AND r.is_current = true"
            + clause + " RETURN a.sid AS src, r.etype AS kind, b.sid AS dst, r.sid AS id",
            params)
        return sorted(result.rows, key=lambda e: (e["src"], e["kind"], e["dst"]))

    async def close(self):
        await self.graph.close()
