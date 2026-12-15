# ClauseTrace

A deal team reviews proposed disclosures and revisits earlier conclusions as evidence changes within a session.

## Session

**Private review session**

One authorized reviewer works on one deal in an isolated temporary workspace. They can ask several questions, add evidence and compare revisions until they end the session or a server deadline expires. A new session starts empty.

**Access ended**

The server has revoked the session. Requests, links and outstanding work can no longer return results. [Cleanup](docs/adr/0002-session-only-review.md) may still be pending.

**Cleanup complete**

The service verified that the private workspace, its storage and keys were removed and its processes stopped. This status covers the application’s temporary copies. The reviewer’s own originals remain in their custody.

## Review

**Release rehearsal**  
A read-only comparison of the same batch of **AccessRequests** under current and proposed evidence. It keeps past disclosures separate from requests awaiting review.

**Ready for counsel**  
A review status indicating that a proposed route has evidence for its required **Conditions** and no unresolved conflict. Only a human can authorize release.

**AccessRequest**  
A proposal to share specified material with a recipient on a particular deal, for a stated purpose and date.  
_Avoid_ permission, disclosure

**Condition**  
A requirement attached to one route for sharing. It may be satisfied, ruled out or unresolved.

**Event**  
An occurrence such as completion of a sale or an actual disclosure, described by evidence and a date when known.  
_Avoid_ forecast, upload

**Decision**  
A dated review of an **AccessRequest** with the status of each route, its **Path** and any unresolved **Conditions**. A person retains control of access.  
_Avoid_ approval, **Verdict**

**Watch**  
A dependency on a scoped **Condition**, such as a particular deal closing by a specified date. New evidence in this session could change a **Decision**.

**Reopen**  
Start a successor review of a **Decision** because relevant evidence changed. The earlier review remains available until the session ends.
_Avoid_ overwrite, revoke

**Notice task**  
A draft follow-up for counsel arising from an evidenced **Event** under a particular clause. It expires with the session.
_Avoid_ sent notice

## Evidence

**SourceVersion**  
One fixed edition of a document with a known origin. A separately signed amendment is its own source.

**Span**  
A precisely locatable passage in a particular **SourceVersion**.  
_Avoid_ summary

**Path**  
An ordered explanation of how a **Check** or **Decision** reaches its evidence, with cited **Spans** and any missing steps.  
_Avoid_ model reasoning

**Check**  
One statement evaluated against a declared collection of evidence. In ContractNLI the collection is exactly one agreement.

**EvidencePack**  
The selected **Spans** for one **Check** and the **Path** to each one.

**Verdict**  
The assessment of one **Check** as entailed, contradicted or unmentioned, with supporting **Spans** where applicable.  
_Avoid_ **Decision**, access status

