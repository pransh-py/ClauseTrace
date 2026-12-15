"""A rehearsal changes a comparison only. The queue never grants access."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
import secrets
import time
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class RequestData(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    recipient: str = Field(min_length=1, max_length=48)
    file: str = Field(min_length=1, max_length=65)
    role: Literal["purchaser","lender","other"]
    purpose: Literal["unknown","evaluation","participant"] = "unknown"
    date_on: date = Field(ge=date(2014,4,17), le=date(2014,7,31))
    history: bool = False


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")
    closing: bool = False
    purpose: set[str] = Field(default_factory=set, max_length=24)
    consent: set[str] = Field(default_factory=set, max_length=24)

    def validate_scope(self, ids):
        if not (self.consent | self.purpose) <= set(ids):
            raise ValueError("Select an existing request")


def examples():
    return {
        k:RequestData(recipient=who,file=what,role=role,date_on="2014-07-"+day,
                      purpose=purpose,history=k.startswith("H"))
        for k,who,what,role,day,purpose in [
            ("A01","Oak Partners","Operating assumptions","purchaser","03","evaluation"),
            ("A02","Oak Partners","Generation forecast","purchaser","03","participant"),
            ("A03","Riya Mehta","Diligence files","purchaser","03","unknown"),
            ("A04","Meridian Bank","Financing terms","lender","02","evaluation"),
            ("H05","Haven Capital","Plant summary","purchaser","02","evaluation"),
        ]}


def edge(edges, src, rel, target=None):
    return next((e for e in edges if e["src"] == src and e["rel"] == rel
                 and (not target or e["dst"] == target)), None)


def decision(key, request, evidence, edges):
    role = "role:"+request.role
    route = edge(edges, role, "CAN_USE")
    condition = edge(edges,role,"REQUIRES")
    consent = edge(edges,"route:consent","REQUIRES")
    steps, missing = [], []
    watches = ["consent:"+key]
    if route:
        steps.append(dict(title="Recipient category", detail=request.role.title()+" listed in the amendment",
                          citation=route, state="match"))
    else:
        missing.append("role")
        steps.append(dict(title="Unverified category", detail="No matching recipient branch in the selected excerpts.",
                          citation=consent,state="open"))
    if condition:
        watches.append("closing")
        definition = edge(edges,condition["dst"],"DEFINED_BY")
        completion = edge(edges,definition["dst"],"OCCURRED_ON") if definition else None
        steps.append(dict(title="Actual closing required",detail="A scheduled date is insufficient.",
                          citation=definition or condition,state="match"))
        if evidence.closing and completion:
            when = date.fromisoformat(completion["dst"].split(":")[1])
            applies = request.date_on >= when
            if not applies:
                missing.append("late")
            steps.append(dict(title="Closed "+when.strftime("%-d %b %Y"),
                              detail="On or before the requested date." if applies else "The request predates closing.",
                              citation=completion,state="match" if applies else "alert"))
        else:
            missing.append("closing")
            steps.append(dict(title="No closing record",detail="Find a completion filing for this sale.",
                              citation=condition,state="open"))
    if route:
        proof = request.purpose
        if proof == "unknown" and key in evidence.purpose:
            proof = "evaluation"
        required = edge(edges,route["dst"],"ALLOWS","proof:"+("participating" if proof=="participant" else "purpose"))
        verified = proof != "unknown" and bool(required)
        if not verified:
            missing.append("purpose")
            watches.append("purpose:"+key)
        steps.append(dict(title="Evaluation purpose" if proof!="participant" else "Direct participation",
                          detail=("Recorded in this scenario." if verified else "Confirm direct participation or evaluation need to know."),
                          citation=required,state="match" if verified else "open"))
    separate = key in evidence.consent and bool(consent)
    if separate:
        steps.append(dict(title="Prior written consent",detail="Assumed for this exact recipient, file and date.",
                          citation=consent,state="match"))
    ready = (not missing or separate) and not request.history
    if request.history:
        label = "Check consent" if "late" in missing and not separate else "Review prior share"
    elif ready:
        label = "Ready for counsel"
    else:
        label = {"closing":"Closing unverified","late":"Before closing","role":"Check recipient",
                 "purpose":"Needs purpose"}[missing[0]]
        if "closing" in missing and "purpose" in missing:
            label = "Closing + purpose"
    return dict(ready=ready, label=label, missing=missing, steps=steps, watches=watches,
                route="Prior written consent" if separate else "Representative",
                warning="Manual historical review only. Never retroactively authorized." if request.history else None)


def rehearse(rows, base, proposed, edges, affected_roles):
    proposed.validate_scope(rows)
    changed_scope = (base.consent ^ proposed.consent) | (base.purpose ^ proposed.purpose)
    if base.closing != proposed.closing:
        changed_scope |= {key for key,row in rows.items() if row.role in affected_roles}
    results = []
    for key, row in rows.items():
        before = decision(key,row,base,edges)
        after = decision(key,row,proposed,edges) if key in changed_scope else before
        results.append({"id":key,**row.model_dump(mode="json"),"before":before,"after":after,
                        "changed":before!=after,"revisited":key in changed_scope})
    return dict(rows=results, newly_ready=[x["id"] for x in results if not x["before"]["ready"] and x["after"]["ready"]],
                lost=[x["id"] for x in results if x["before"]["ready"] and not x["after"]["ready"]],
                changed=[x["id"] for x in results if x["changed"]])


@dataclass
class Session:
    created: float = field(default_factory=time.monotonic)
    touched: float = field(default_factory=time.monotonic)
    generation: str = field(default_factory=lambda:secrets.token_hex(16))
    rows: dict = field(default_factory=examples)
    base: Evidence = field(default_factory=Evidence)
    history: list = field(default_factory=list)
    archived_paths: list = field(default_factory=list)
    tasks: dict = field(default_factory=dict)
    version: int = 1
    last_ask: float = 0

    def dispose(self):
        """Release collections even when an in-flight handler still holds this object."""
        self.generation = ""
        self.rows.clear()
        self.history.clear()
        self.archived_paths.clear()
        self.tasks.clear()
        self.base.consent.clear()
        self.base.purpose.clear()
        self.base.closing = False

    def remaining(self):
        if not self.generation:
            return 0
        return max(0, min(self.created+7200,self.touched+900)-time.monotonic())

    def require(self, generation, version):
        if not self.remaining() or generation != self.generation or version != self.version:
            raise ValueError("Review changed or expired. Refresh the workspace.")

    def revise(self, evidence, changes):
        if self.base == evidence:
            return
        if len(self.history) >= 60:
            raise ValueError("Session revision limit reached. Start a fresh review.")
        # Requests are append-only for the session. Intern the complete assessment,
        # including its exact citation versions, so older paths are never recomputed.
        def keep(path):
            try:
                return self.archived_paths.index(path)
            except ValueError:
                self.archived_paths.append(path)
                return len(self.archived_paths)-1

        rows = [dict(id=r["id"], before=keep(r["before"]), after=keep(r["after"]))
                for r in changes["rows"] if r["changed"]]
        self.history.append(dict(version=self.version, before=self.base.model_dump(mode="json"),
                                 after=evidence.model_dump(mode="json"), changed=changes["changed"],
                                 newly_ready=changes["newly_ready"],lost=changes["lost"], rows=rows))
        self.base = evidence
        self.version += 1

    def add(self, data):
        if len(self.rows)>=24:
            raise ValueError("This public session accepts 24 cases.")
        key = ("H" if data.history else "A")+f"{len(self.rows)+1:02d}"
        self.rows[key] = data
        self.version += 1
        return key

def alternatives(rows, base, trial, edges, roles):
    """Compare additions, never removals, from one common saved revision."""
    from itertools import combinations
    keys = ("closing", "consent", "purpose")
    # The menu needs only gains. Histories and already-ready requests cannot
    # contribute. Scope all reuse to this graph read and this call.
    pending = {}
    ready = {}
    for key, row in rows.items():
        if row.history:
            continue
        prior = decision(key, row, base, edges)
        if not prior["ready"]:
            pending[key] = prior["missing"]
            ready[(key, base.closing and row.role in roles, key in base.consent, key in base.purpose)] = False

    def can_advance(key, candidate):
        row = rows[key]
        state = (key, candidate.closing and row.role in roles,
                 key in candidate.consent, key in candidate.purpose)
        if state not in ready:
            ready[state] = decision(key, row, candidate, edges)["ready"]
        return ready[state]

    scopes = {}
    for field_name in keys[1:]:
        chosen = sorted(getattr(trial, field_name))
        fallback = next((key for key, missing in pending.items()
                         if field_name == "consent" or "purpose" in missing), None)
        scopes[field_name] = chosen or ([fallback] if fallback else [])
    results = []
    for count in range(1, len(keys)+1):
        for subset in combinations(keys, count):
            candidate = base.model_copy(deep=True)
            for key in subset:
                if key == "closing":
                    candidate.closing = True
                else:
                    getattr(candidate, key).update(scopes[key])
            candidate.validate_scope(rows)
            advanced = [key for key in pending if can_advance(key, candidate)]
            results.append(dict(keys=subset, gain=len(advanced),
                                newly_ready=advanced, evidence=candidate.model_dump(mode="json")))
    return scopes, results
