"""Curated public evidence. Exact excerpts and our editorial summaries are separate.

The demo is scoped to these excerpts. The offline benchmark never imports this module.
"""
from dataclasses import dataclass
from datetime import datetime
import re
import secrets
import json

from selfgraph import Extraction, SelfGraph, HydraDBStore

from .config import GRAPH_PORT, HOME
from .graph import source_key

_BASE = "https://www.sec.gov/Archives/edgar/data/916457/000091645714000028/"


@dataclass(frozen=True)
class Exhibit:
    key: str
    title: str
    section: str
    date: str
    url: str
    fragments: tuple[str, ...]
    summary: str

    @property
    def text(self):
        return "\n".join(self.fragments)

    def record(self):
        offsets, start = [], 0
        for text in self.fragments:
            offsets.append([start, start+len(text)])
            start += len(text)+1
        return {**vars(self), "digest": source_key(self.text), "ranges": offsets}


SOURCES = (
    Exhibit("nda", "Confidentiality agreement", "Ex. 10.4 · §§1(c), 2(a)", "2014-02-19",
            _BASE+"exhibit104-confidentiality.htm",
            ("without the prior written consent", "Representatives who are actively and directly participating",
             "otherwise need to know the Confidential Information for the purpose of evaluating"),
            "Check direct participation or the need to know for evaluation. Written consent is a separate route."),
    Exhibit("amendment", "Amendment to the NDA", "Ex. 10.5 · §1", "2014-04-17",
            _BASE+"exhibit105-amendmenttoconf.htm",
            ("actual or potential lenders and, from and after the Closing Date (as defined in the Agreement), potential and actual purchasers",),
            "Lenders and purchasers enter through different branches. Only the purchaser branch depends on closing."),
    Exhibit("sale", "Purchase and sale agreement", "Ex. 10.1 · Definitions", "2014-04-17",
            _BASE+"exhibit101-purchaseandsale.htm", ("“Closing Date” means the date on which the Closing occurs.",),
            "Use actual completion. An expected date cannot establish the event."),
    Exhibit("filing", "Completion filing", "Form 8-K · Item 2.01", "2014-07-03",
            _BASE+"cpn_8kxjulyx7x2014xclosing.htm",
            ("On July 3, 2014, Calpine Corporation (“Calpine”) completed the sale of six of its power plants in the Southeast segment to NatGen Southeast Power LLC",),
            "Calpine reported completion of the six-plant sale. July 3 is the event date."),
)
NOTICE = Exhibit("notice", "Nimble and HPE", "Confidentiality agreement · §9", "2017",
    "https://www.sec.gov/Archives/edgar/data/1452751/000119312517086167/d334994dex99e3.htm",
    ("HPE shall notify the Company of any information shared with Associates of HPE within fifteen (15) business days after such disclosure.",),
    "A qualifying disclosure during diligence can trigger a notice. Check the recipient, subject, event and calendar.")
OTHER_DEAL = Exhibit("guadalupe", "Guadalupe Energy Center", "Acquisition note", "2014-02-26",
    "https://www.sec.gov/Archives/edgar/data/916457/000091645714000016/R8.htm",
    ("On February 26, 2014, we, through our indirect, wholly-owned subsidiary Calpine Guadalupe GP, LLC, completed the purchase of a power plant",),
    "Calpine acquired a Texas plant through a subsidiary. This is a different transaction from the Southeast sale.")
BY_KEY = {s.key:s for s in (*SOURCES, NOTICE, OTHER_DEAL)}


def combined(sources):
    spans, mapping, text = [], {}, ""
    for source in sources:
        for i, excerpt in enumerate(source.fragments):
            spans.append([len(text), len(text)+len(excerpt)])
            mapping[len(spans)-1] = (source.key, i)
            text += excerpt+"\n"
    return {"id":"public-"+source_key(text)[:16],"text":text,"spans":spans}, mapping


class DealExtractor:
    """Operator-scoped public deal grammar. Emits typed, quoted SelfGraph facts."""
    async def extract(self, document):
        source = next(s for s in BY_KEY.values() if s.text == document.text)
        entities, edges = {}, []

        def link(src, rel, dst, part=0):
            for entity in (src, dst):
                kind, name = entity.split(":",1)
                entities[entity] = dict(id=entity, name=kind+" "+name, type=kind.title())
            a,b = source.record()["ranges"][part]
            evidence = dict(source_id=source.key, quote=document.text[a:b], start_offset=a, end_offset=b)
            edges.append(dict(from_entity=src, type=rel, to_entity=dst, evidence=[evidence],
                              properties=dict(source=source.key, part=part, start=a, end=b,
                                              digest=source_key(document.text))))
        text = document.text
        if "prior written consent" in text:
            link("route:consent","REQUIRES","proof:writing")
            if "directly participating" in text:
                link("route:representative","ALLOWS","proof:participating",1)
            if "need to know" in text:
                link("route:representative","ALLOWS","proof:purpose",2)
        if "from and after" in text:
            immediate, conditional = text.split("from and after",1)
            for name in ("lender","purchaser"):
                if name in immediate or name in conditional:
                    link("role:"+name, "CAN_USE", "route:representative")
                if name in conditional and "Closing Date" in conditional:
                    link("role:"+name, "REQUIRES","gate:closing")
        if "“Closing Date” means" in text and "Closing occurs" in text:
            link("gate:closing","DEFINED_BY","fact:completion")
        if "completed the sale" in text and "Calpine" in text and "NatGen Southeast Power" in text:
            found = re.search(r"\b[A-Z][a-z]+ \d{1,2}, \d{4}", text)
            if found:
                actual = datetime.strptime(found[0], "%B %d, %Y").date().isoformat()
                link("fact:completion","OCCURRED_ON","date:"+actual)
        if "completed the purchase" in text and "Calpine Guadalupe" in text:
            found = re.search(r"\b[A-Z][a-z]+ \d{1,2}, \d{4}", text)
            if found:
                actual = datetime.strptime(found[0], "%B %d, %Y").date().isoformat()
                link("fact:guadalupe","OCCURRED_ON","date:"+actual)
        if "HPE shall notify" in text and "business days after such disclosure" in text:
            days = re.search(r"\((\d+)\) business days",text)[1]
            link("event:disclosure","NOTICE_AFTER","businessdays:"+days)
        if not edges:
            raise ValueError(f"Missing links for {source.key}")
        return Extraction(entities=list(entities.values()), relations=edges)


class DealLedger:
    def __init__(self):
        self.ns = "public_"+secrets.token_hex(10)
        self.graph = SelfGraph(HydraDBStore(f"bolt://127.0.0.1:{GRAPH_PORT}",
            auth=(HOME/"graph-token").read_text().strip()), namespace=self.ns, extractor=DealExtractor())
        self.expected = {}
        self.versions = {}

    async def load(self):
        await self.graph.initialize()
        for s in BY_KEY.values():
            result = await self.graph.insert.text(s.text, source_id=s.key)
            self.versions[s.key] = result.source_version
            for r in result.relations:
                if r.id in self.expected or r.properties.get("source") != s.key:
                    raise RuntimeError("Conflicting extraction")
                self.expected[r.id] = self.binding(
                    r.from_entity, r.type, r.to_entity, r.revision, r.properties)
        await self.read()

    @staticmethod
    def binding(src, rel, dst, revision, properties):
        # Bind the entire relation to its citation, preserving JSON type differences.
        return json.dumps([src, rel, dst, revision, properties], sort_keys=True, allow_nan=False)

    async def read(self):
        rows = await self.graph.run_cypher(
            "MATCH (a:Entity)-[r:RELATES]->(b:Entity) WHERE a.ns = $n AND r.ns = $n "
            "AND b.ns = $n AND r.is_current = true "
            "RETURN a.sid AS src,r.etype AS rel,b.sid AS dst,r.sid AS rid,r.doc AS payload",
            {"n":self.ns})
        if (not self.expected or len(rows.rows) != len(self.expected) or
                self.expected.keys() != {r["rid"] for r in rows.rows}):
            raise RuntimeError("Evidence revision unavailable")
        results = []
        for row in rows.rows:
            payload = json.loads(row.pop("payload"))
            meta = json.loads(payload["properties_json"])
            binding = self.binding(row["src"], row["rel"], row["dst"], payload["revision"], meta)
            if (payload["id"] != row["rid"] or payload["ns"] != self.ns or
                    payload["is_current"] is not True or self.expected[row["rid"]] != binding):
                raise RuntimeError("Inconsistent evidence revision")
            source = BY_KEY[meta["source"]]
            if (set(meta) != {"source","part","start","end","digest"} or
                type(meta["part"]) is not int or not 0 <= meta["part"] < len(source.fragments) or
                [meta["start"], meta["end"]] != source.record()["ranges"][meta["part"]] or
                source_key(source.text) != meta["digest"] or
                source.text[meta["start"]:meta["end"]] != source.fragments[meta["part"]]):
                raise RuntimeError("Invalid citation range")
            results.append({**row, **meta, "version":self.versions[source.key]})
        return sorted(results,key=lambda x:(x["src"],x["rel"],x["dst"]))

    async def affected_roles(self, proof):
        # Walk backwards from an observed event to roles depending on that definition.
        bindings = [json.loads(value)[:3] for value in self.expected.values()]
        current = [proof]
        for rel in ["OCCURRED_ON","DEFINED_BY","REQUIRES"]:
            result = await self.graph.run_cypher(
                "MATCH (a:Entity)-[r:RELATES]->(b:Entity) WHERE a.ns = $n AND r.ns = $n "
                "AND b.ns = $n AND b.sid IN $targets AND r.etype = $rel AND r.is_current = true "
                "RETURN a.sid AS predecessor", {"n":self.ns,"targets":current,"rel":rel})
            expected = {src for src,typ,dst in bindings if typ == rel and dst in current}
            current = [v["predecessor"] for v in result.rows]
            if set(current) != expected or len(current) != len(expected):
                raise RuntimeError("Inconsistent dependency traversal")
        return {p.split(":",1)[1] for p in current if p.startswith("role:")}

    async def close(self):
        await self.graph.close()
