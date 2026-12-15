"""Independent integration audit on the five fictional requests and public sources."""
import argparse
import asyncio
import itertools
import json
from collections import Counter
from pathlib import Path

from clausetrace.exhibits import DealLedger, BY_KEY
from clausetrace.review import Evidence, decision, edge, examples, rehearse


def subsets(ids):
    return [set(items) for count in range(len(ids)+1) for items in itertools.combinations(ids,count)]


def evaluate(rows, edges, roles):
    totals=Counter()
    missed=[]
    options=subsets(list(rows))
    for consent,purpose,closing in itertools.product(options,options,[True,False]):
        proposal=Evidence(closing=closing,consent=consent,purpose=purpose)
        for base,trial in ((Evidence(),proposal),(proposal,Evidence())):
            actual = rehearse(rows,base,trial,edges,roles)
            totals["comparisons"]+=1
            for current in actual["rows"]:
                key=current["id"]
                totals["request_checks"]+=1
                full=decision(key,rows[key],trial,edges)
                changed=decision(key,rows[key],base,edges)!=full
                totals["changed"]+=changed
                totals["rechecked"]+=current["revisited"]
                totals["unaffected_rechecked"]+=current["revisited"] and not changed
                if current["after"]!=full or (changed and not current["revisited"]):
                    missed.append(key)
                if rows[key].history and current["after"]["ready"]:
                    raise ValueError("Historical disclosure was cleared")
    totals["missed"]=len(missed)
    if missed:
        raise ValueError(f"Dependency traversal missed {len(missed)} case changes")
    return dict(totals)


async def audit():
    ledger=DealLedger()
    try:
        await ledger.load()
        edges=await ledger.read()
        closing=edge(edges,"fact:completion","OCCURRED_ON")
        unrelated=edge(edges,"fact:guadalupe","OCCURRED_ON")
        roles=await ledger.affected_roles(closing["dst"])
        wrong=await ledger.affected_roles(unrelated["dst"])
        if roles!={"purchaser"} or wrong or closing["source"]!="filing":
            raise ValueError("Wrong deal or role association")
        rows=examples()
        for item in edges:
            doc=BY_KEY[item["source"]]
            if doc.text[item["start"]:item["end"]]!=doc.fragments[item["part"]]:
                raise ValueError("Quote drift")
        example=rehearse(rows,Evidence(),Evidence(closing=True),edges,roles)
        if example["newly_ready"]!=["A01","A02"]:
            raise ValueError("Wrong closing effect")
        totals=evaluate(rows,edges,roles)
        return {"benchmark":False,"fixture":"Calpine example with five fictional requests",
                "scope":"All consent and purpose subsets with and without closing, from and back to the empty base.",
                "interpretation":"Traversal compared with full recomputation of the same rules. No accuracy or savings claim.",
                "edges":len(edges),"roles":sorted(roles),"unrelated_roles":sorted(wrong),**totals}
    finally:
        await ledger.close()


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--out", type=Path)
    args=parser.parse_args()
    value=json.dumps(asyncio.run(audit()),sort_keys=True,indent=2)+"\n"
    if args.out:
        args.out.write_text(value)
    print(value)
