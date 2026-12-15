"""Export one fixed public example. Never accept session data or input documents."""
import argparse
import asyncio
import json
from pathlib import Path

from clausetrace.exhibits import DealLedger, SOURCES
from clausetrace.handoff import counsel_note
from clausetrace.review import Evidence, Session, edge


def projection(edges, roles):
    if roles != {"purchaser"}:
        raise ValueError("Unexpected event scope")
    sources = {s.key:s for s in SOURCES}
    links = []
    for e in edges:
        if e["source"] not in sources:
            continue
        s = sources[e["source"]]
        record = s.record()
        part = e["part"]
        if (type(part) is not int or not 0 <= part < len(s.fragments)
                or record["ranges"][part] != [e["start"],e["end"]]
                or record["digest"] != e["digest"]):
            raise ValueError("Invalid public source")
        links.append(dict(src=e["src"], rel=e["rel"], dst=e["dst"],
                          ref=f"{s.key}-{part}", bounds=[e["start"],e["end"]]))
    if len(links) != 8:
        raise ValueError("Incomplete public graph")

    def view(note):
        def ref(step):
            c = note["citations"][step["ref"]-1]
            return f"{c['key']}-{c['part']}"
        requests = []
        for item in note["requests"]:
            row = {key:item[key] for key in ("id","date_on","group","change","label",
                                              "previous_label","route","previous_route","missing")}
            row["primary"] = [ref(s) for s in item["steps"]]
            requests.append(row)
        return dict(rows=requests, newly_ready=note["newly_ready"],lost=note["lost"],
                    saved=note["saved"],trial=note["trial"])

    initial = Session()
    closed = Session(base=Evidence(closing=True))
    return dict(
        benchmark=False, roles=sorted(roles),
        sources=[dict(key=s.key, url=s.url, section=s.section,
                      fragments=list(s.fragments), sha256=s.record()["digest"]) for s in SOURCES],
        links=sorted(links,key=lambda e:(e["src"],e["rel"],e["dst"])),
        closing=view(counsel_note(initial,Evidence(closing=True),edges,roles)),
        withdrawal=view(counsel_note(closed,Evidence(consent={"A01"}),edges,roles)))


async def run():
    ledger = DealLedger()
    try:
        await ledger.load()
        edges = await ledger.read()
        event = edge(edges,"fact:completion","OCCURRED_ON")
        roles = await ledger.affected_roles(event["dst"])
        return projection(edges,roles)
    finally:
        await ledger.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    output = parser.parse_args().out
    data = asyncio.run(run())
    output.parent.mkdir(exist_ok=True,parents=True)
    with output.open("x",encoding="utf-8") as f:
        json.dump(data,f,ensure_ascii=False,indent=2,sort_keys=True)
        f.write("\n")
    print("Saved the public file review and the consent alternative",output)
