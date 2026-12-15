"""Verify all seven options against the original full rule computation."""
import asyncio
from collections import Counter
from itertools import combinations, product
from statistics import median
from time import perf_counter
from unittest.mock import patch
import json

from clausetrace import review
from clausetrace.review import Evidence, Session, RequestData, alternatives, rehearse
from tests.test_sessions import FakeLedger
from tests.test_review import edges


def full_queue():
    sample=Session()
    while len(sample.rows)<24:
        role=("lender","purchaser","other")[len(sample.rows)%3]
        sample.add(RequestData(recipient="Sample",role=role,file="Fictional record",
                               date_on="2014-07-03",purpose="unknown"))
    return sample


def compare(rows,edges,roles,base,trial):
    saved=base.model_copy(deep=True)
    original=trial.model_copy(deep=True)
    scopes,choices=alternatives(rows,base,trial,edges,roles)
    assert (base,trial)==(saved,original)
    assert len(choices)==7
    fields=("closing","consent","purpose")
    assert [x["keys"] for x in choices]==[keys for n in range(1,4) for keys in combinations(fields,n)]
    for item in choices:
        candidate=base.model_copy(deep=True)
        for key in item["keys"]:
            if key=="closing":
                candidate.closing=True
            else:
                getattr(candidate,key).update(scopes[key])
        expected=rehearse(rows,base,candidate,edges,roles)["newly_ready"]
        assert Evidence.model_validate(item["evidence"])==candidate
        assert item["newly_ready"]==expected
        assert item["gain"]==len(expected)


def test_compare_all_public_changes(edges):
    rows=review.examples()
    # Mix overlapping scopes, prior data and empty fallback choices in both directions.
    subsets=[set(k) for count in range(6) for k in combinations(rows,count)]
    bases=[Evidence(),Evidence(closing=True,consent={"A01"},purpose={"A03"})]
    for i,(letter,purpose,filing) in enumerate(product(subsets,subsets,[False,True])):
        trial=Evidence(consent=letter,purpose=purpose,closing=filing)
        compare(rows,edges,{"purchaser"},bases[i%2],trial)
        compare(rows,edges,{"purchaser"},trial,Evidence())


def test_24_requests_overlap_without_cross_file_reuse(edges):
    rows=full_queue().rows
    scope=set(rows)
    base=Evidence(consent={"A08","A09"},purpose={"A10"})
    for trial in (Evidence(),Evidence(consent=scope,purpose=scope,closing=True),
                  Evidence(consent={"A23"},purpose={"A06","A08"})):
        compare(rows,edges,{"purchaser"},base,trial)


def count_decisions(rows,edges):
    calls=Counter()
    original=review.decision
    def counted(key,row,facts,edges):
        calls[key]+=1
        return original(key,row,facts,edges)
    with patch.object(review,"decision",counted):
        alternatives(rows,Evidence(),Evidence(closing=True),edges,{"purchaser"})
    return calls


def test_leave_the_unaffected_lender_alone(edges):
    rows=full_queue().rows
    calls=count_decisions(rows,edges)
    assert calls["A04"]<=1
    assert sum(calls.values())<=2*len(rows)+6


def profile():
    ledger=FakeLedger()
    asyncio.run(ledger.load())
    for rows in [review.examples(),full_queue().rows]:
        counts=count_decisions(rows,ledger.edges)
        base=Evidence()
        trial=Evidence(closing=True)
        timings=[]
        for _ in range(5):
            alternatives(rows,base,trial,ledger.edges,{"purchaser"})
        for _ in range(201):
            start=perf_counter()
            _,res=alternatives(rows,base,trial,ledger.edges,{"purchaser"})
            timings.append((perf_counter()-start)*1000)
        print(json.dumps(dict(requests=len(rows),decision_calls=sum(counts.values()),
                              bank_calls=counts["A04"],gains=[r["gain"] for r in res],
                              trials=len(timings),median_ms=round(median(timings),3))))


if __name__=="__main__":
    profile()
