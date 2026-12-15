> **Reading the current product** — This board records the proposal. Start with [the illustrated example and architecture](../ClauseTrace-explained.docx) and [what is verified today](../READINESS.md). The current file queue uses explicit rules. The LLM runs in a separate claim checker. Private ingestion is disabled.

# ClauseTrace | Who can see a deal file, and which decisions need another look?

**Architecture proposal · 13 December 2026 · [Hackathon brief and timing](https://luma.com/hlswhrnt)**

[Editable Excalidraw board](ClauseTrace.excalidraw) · [18-page PDF](../../output/pdf/ClauseTrace.pdf) · [Shared vocabulary](../../GLOSSARY.md) · [Review dependencies](../adr/0001-review-dependencies.md) · [Session lifetime and deletion](../adr/0002-session-only-review.md)

**Private reviews last one session.** Open the agreements inside the customer’s environment, ask follow-up questions and compare amendments while the workspace is active. End the session to revoke access and delete the working copies, graph, indexes and review history. A later review starts empty. The public demo accepts only the supplied public exhibits. This is a design proposal. Deletion has yet to be implemented and tested.

Open the drawing with **File → Open** in [Excalidraw](https://excalidraw.com/). Read across each row, starting at the upper left. The numbered frames correspond to the PDF pages. Select the exhibit references in frame 05 for links to the filings.

| If you have… | Read | What to look for |
|---|---|---|
| One minute | 01, 02, 09 | Which evidence moves the most requests to counsel? |
| A confidential agreement | 03, 17, 18 | Where do the documents go, and how does the reviewer know cleanup finished? |
| Five minutes | 03–08, 10 | How the evidence reaches the screen and which actions require a real event. |
| The judging slot | 11–16 | The fair comparison, the known miss and what a buyer could verify. |

## 01 · A deal team has 20 minutes before the next data-room release

**Which piece of evidence should the coordinator chase first?** A missed restriction can matter even when it affects a single file. The coordinator also needs to know which delay is holding up several requests. The proposed **release rehearsal** answers both questions. It lets counsel try a change against the batch, see the requests that would become ready, and separate earlier disclosures that might need a second look.

![Illustrative Calpine release rehearsal](rehearsal.png)

Start with four open requests and a past disclosure. The coordinator can either obtain the completion record, look for a narrowly scoped consent, or confirm a purchaser’s purpose. Assuming all other listed checks hold, those three changes would move **two, one and zero** new requests to counsel respectively. The last option becomes valuable once closing is documented. A past share always stays outside that count.

This is the product’s central bet. A ranked list of relevant paragraphs can help a reviewer read an individual agreement. A coordinator needs the **difference between two possible release lists**, the proof behind each change, and an independent warning about any earlier disclosure. The graph supplies the reusable links between files, roles, conditions, events and prior decisions. The review rules compute the difference. No novelty or accuracy claim is established until the behavior is demonstrated.

## 02 · Open the request that still needs attention

Imagine that Riya, a prospective purchaser, asks for diligence files on 3 July 2014. The coordinator finds an NDA that limits who may receive them. An amendment adds purchasers, subject to a condition. Another agreement defines the condition. A fourth document proves when it occurred. Which documents should the lawyer open, and what can the coordinator do while the lawyer checks?

> **Needs evidence.** The purchaser category applies on the documented closing date. Confirm whether Riya is actively and directly participating in the evaluation or needs these files to evaluate the transaction. No access has changed.

That is the proposed detail view for A03. Immediately below it, show the four highlighted passages, a missing-purpose field and any independent consent. Make every conclusion inspectable in one click. An unresolved request stays in the queue until the session ends. If new evidence arrives during the review, show the previous and current findings side by side with the reason for the change.

**Scope.** This is a design for counsel-assisted review. The transaction exhibits are public. Riya, the requests, changes and event logs are hypothetical. The examples illustrate readings of the specified documents. Counsel would need the full agreement set and facts. This draft includes no working application, access-control integration, executed legal decisions or official benchmark results.

## 03 · One application, two entry points

![How the same retrieval and answer logic serves a review and a benchmark](overview.png)

The Python web application and the command-line evaluation runner use the same Retriever and Answerer code. Only the review workflow combines answers with case facts. Each deployment controls its own data, credentials, model endpoints and storage. A request cannot switch deployments.

| Deployment | What it can read | What survives a review |
|---|---|---|
| Private review | One authorized deal in a dedicated encrypted workspace, with its own HydraDB process and local models. | After verified cleanup, only a short-lived, content-free status receipt and aggregate operational metrics. |
| Public demo | Approved public exhibits and fictional request data. No private uploads. | The read-only public graph and indexes. End the visitor session to clear its requests and results. |
| Offline evaluation | Locked ContractNLI inputs. Only the scorer can open gold labels. | The benchmark manifest, predictions, timings and replay files in a separate location. |

### What each module promises

| Module and proposed interface | What it owns | What callers must know |
|---|---|---|
| Session · `open()`, `end()`, `status(receipt)` | Authorize one workspace, enforce deadlines, stop work and verify disposal. | Every private operation requires a live session. Only cleanup and its limited status check may continue after revocation. |
| Corpus · `load(scope) → SourceVersion[]` | Validate digests and prepare canonical text and offsets within the assigned store. | Private originals and derived text stay in the temporary workspace. Stop on a digest mismatch. |
| GraphBuilder · `ingest(sources) → GraphRevision` | SelfGraph extraction, reference resolution, verified links, staging and publication. | The expensive step runs before queries. A failed revision cannot serve current answers. |
| Retriever · `retrieve(check, scope, budget) → EvidencePack` | Ranking, graph traversal, deduplication, whole-span packing, path and source order. | Reads a pinned revision. A missing link and an unavailable database are different outcomes. |
| Answerer · `answer(check, pack) → Verdict` | Same model request and citation validation across all three retrieval adapters. | A bad response is a recorded failure. An unmentioned statement is a valid prediction. |
| ReviewQueue · `review(request, asOf, knownAt) → Decision` and `recordChange(change) → affectedReviews` | Conditions by route, watches, successor reviews and draft tasks. | Record dependencies inside the session before showing a completed review. Repeated events must be safe to replay there. |
| TraceView · `show(decision)` | Highlight cited text, changed inputs, previous findings and open questions. | Recheck access before rendering any private result. Never infer legal status or grant access. |
| EvalHarness · `make eval` | Isolation, paired runs, scoring, timing, accounting and reproducible outputs. | Requires pinned data, model access and a price manifest. Only scoring can read test labels. |

These are proposed interfaces. There is no Makefile in this draft.

**Why these boundaries fit the contest.** A lawyer and a judge need different outputs from the same evidence. The Retriever is where we swap implementations. ReviewQueue handles effective dates, alternate consent, changes and duplicate tasks. A separate supervisor enforces private expiry and cleanup even if the web process stops. Only the offline runner records experiment data for replay.

| Alternative | What it does well | Reason to choose differently here |
|---|---|---|
| Send the whole NDA to the model | Straightforward for short agreements. Worth a separate cost diagnostic. | Longer inputs vary in price. We still need recorded dependencies to know which reviews to reopen. |
| Dense search with keyword and list rules | Cheap control that already recovers more evidence on development data. | It leaves event joins, reverse lookups and missing-condition tracking to additional application logic. Keep it as a competitor. |
| Several agents and independently deployed modules | Useful when workflows or teams scale independently. | More model calls and failure paths make it harder to attribute a gain to retrieval in 48 hours. |

## 04 · What SelfGraph and HydraDB actually do

[SelfGraph](https://github.com/hydra-db/selfgraph/blob/main/docs/inserting.md) reads text and proposes relationships grounded in source chunks. [HydraDB](https://github.com/hydra-db/hydradb) stores the graph and executes traversals. ClauseTrace is responsible for checking that a relationship is relevant to this transaction, locating its words and deciding how to treat missing facts.

1. **Freeze inputs.** Within the assigned workspace keep source bytes, canonical text, origin, digest, parsed sections and a reversible offset map. Identify each span by scope, source version and half-open character range. Preserve the supplied ContractNLI span IDs. All retrieval adapters see the same text and segmentation. Keep the answer key out of extraction and indexing.
2. **Build in isolation.** Use a distinct namespace per deal or evaluation NDA and build revision. Configure SelfGraph with `HydraDBStore` over Bolt. Use `insert.text` with a stable `source_id` and a constrained schema for roles, duties, exceptions and events. The [backend documentation](https://github.com/hydra-db/selfgraph/blob/main/docs/backends.md) calls for HydraDB 0.5.0 or newer. Pin the exact tested server image and SDK in the implementation. Fail visibly if the graph is unavailable.
3. **Bind meaning to text.** Keep SelfGraph relation and chunk identifiers. Resolve each extracted claim to an unambiguous source range before using it. Reject guessed offsets. A mapped quote proves where the text came from. Counsel still has to assess its meaning. Add deterministic links from a list item to its introduction, a term to its definition and a reference to its target. Store the link origin with the evidence. An amendment is its own source with links to affected clauses. Replacing the entire base NDA could retire obligations that still apply. See [source replacement](https://github.com/hydra-db/selfgraph/blob/main/docs/inserting.md#replacing-a-source).
4. **Publish safely.** The [HydraDB backend can leave partial writes](https://github.com/hydra-db/selfgraph/blob/main/docs/backends.md#concurrency). Stage a revision in its own namespace within the assigned store. Reuse unchanged source extractions inside that workspace, resolve links against the full revised set, and verify sources, endpoints, counts and citation round-trips. Atomically switch the ready manifest only while the session is active. Pin the revision for each request. On failure, withhold a current finding and label the earlier revision as history. Remove failed staging data. Only the offline benchmark keeps a permanent run record.
5. **Keep time honest.** Track the signed date, event or effective date, and real ingestion time separately. SelfGraph supports [valid-time and recorded-time queries](https://github.com/hydra-db/selfgraph/blob/main/docs/retrieval.md). Resolve the historical legal date against verified facts in the selected revision. Select a revision actually available by the knowledge cutoff. An ingestion today does not establish what the system knew in 2014. The demo simulates arrival by changing the evidence set and labels that simulation.

**First integration checks.** On the public demo, ingest a public NDA, restart the database and resolve a cited relationship back to the same substring. In a private test session, use a synthetic NDA, repeat a query without extracting the document again, then end during a staged write. Verify that the late write cannot publish and the next session starts empty. Both checks are still unrun.

## 05 · Walk a real transaction in both directions

**The reviewer’s question.** Which route might cover a potential purchaser, and what remains to check?

| Step | Source | How the answer changes |
|---|---|---|
| 1 | [Calpine–LS Power NDA, 19 February 2014, §§1(c), 2(a)–(b), 6](https://www.sec.gov/Archives/edgar/data/916457/000091645714000028/exhibit104-confidentiality.htm) | Begin at the disclosure restriction. Resolve the defined group. Retain direct participation or evaluation-related need to know, applicable term, downstream duties and the separate written-consent route. |
| 2 | [Amendment, 17 April, §§1–3](https://www.sec.gov/Archives/edgar/data/916457/000091645714000028/exhibit105-amendmenttoconf.htm) | Expand the defined group. The closing qualifier attaches to purchasers. Lenders have a different branch. The change leaves other conditions to be checked. |
| 3 | [Purchase and Sale Agreement, definition of Closing Date](https://www.sec.gov/Archives/edgar/data/916457/000091645714000028/exhibit101-purchaseandsale.htm) | Resolve the reference to actual closing. A forecast cannot establish this event. |
| 4 | [Calpine Form 8-K, item 2.01 and exhibits 10.1, 10.4, 10.5](https://www.sec.gov/Archives/edgar/data/916457/000091645714000028/cpn_8kxjulyx7x2014xclosing.htm) | Match completion on 3 July 2014 for the six-plant transaction. Preserve the distinct identities of buyer NatGen Southeast Power, its owner and the NDA signatory. |

**A category is only one condition.** For the representative route, check category membership on the requested date and then evaluate the participation **or** need-to-know condition. Keep consent on a separate branch. Require proof of scope, identity, covered material, duration and applicable duties. Evidence that rules out one route cannot rule out an independent alternative. A missing date or conflicting evidence yields an open question. Only label a whole request blocked if the known routes are conclusively unavailable. An eligible request is ready for counsel to review.

### S1–S3 · Change one input at a time

All three checks below use retrospective evidence of the actual closing. They do not assume the 8-K was available on either historical date.

| Scenario | Input | Expected result and reason |
|---|---|---|
| S1 | Purchaser only, 2 July | The purchaser branch is blocked because actual closing followed the request date. Look separately for applicable prior written consent. |
| S2 | Same purchaser, 3 July | The category now applies. Missing evidence about participation or purpose keeps the decision open. |
| S3 | Lender, 2 July | The lender category applies under the amendment. Skip closing and retain the remaining checks. Changing the closing evidence alone should leave this path intact. |

## 06–07 · The graph earns its place when a fact changes

Imagine a lawyer checks a purchaser, then adds a filing while the review is still open. Following citations alone cannot find this review. **There was no filing to cite.** Save a Watch for the exact unanswered question alongside the evidence already used. Its lifetime ends with this session.

The following is a proposed logical model in HydraDB. The names describe application relationships. SelfGraph supplies extracted relations and their supporting chunks. ClauseTrace adds verified source ranges, structural links and review records. The paths below illustrate data, not executable Cypher.

```text
Decision D17 v1 ──CITES─────────► Span ──BELONGS_TO──► Amendment version V2
                └─WATCHES───────► Condition K  ◄──MATCHES── Event E9
                                  deal × actual close       │
                                  by 3 July                 └─CITES──► 8-K span

Decision D17 v2 ──REVISES───────► D17 v1
                ├─RELIES_ON─────► Event E9
                └─WATCHES───────► Purpose for this recipient and material
```

1. **Receive a change.** Verify scope before matching. Use the deal, exhibit references, asset set and party roles. A matching name or date alone is insufficient. Identify superseded spans from the previous revision and any newly evidenced condition. A new conflicting event also needs review.
2. **Find candidates.** From old spans and events, follow incoming `CITES` and `RELIES_ON` relationships. For new facts, resolve the condition key and find incoming `WATCHES`. Scope consent watches by recipient, material, purpose and date. Watch newly added exceptions on the relevant clause as well. Keep links stable across revisions by using canonical span keys scoped to this deal and session.
3. **Check scope again.** Deduplicate active review IDs and filter by event date, amendment scope and relevant branch. If an edit cannot be localized, explicitly request a broader review of that agreement. Only a reviewed successor can supersede a decision. If history storage fails, leave the review visibly incomplete.
4. **Explain the difference.** Show previous and new paths side by side. A reopened item may end with the same conclusion. Scope the prior decision and change ID to the session so a repeated filing cannot produce duplicate reviews. Compare the checked revision with the ready manifest. Retry interrupted work only while the same session remains active. Discard late results and never resume a closed review.

Use fixed, typed lookups for each relationship and enforce namespace, deal and allowed revisions on every step. The [HydraDB Cypher subset](https://github.com/hydra-db/hydradb/blob/main/cypher-compat.md) supports directed patterns. A reverse lookup can bind the target and select its predecessors. [Raw SelfGraph Cypher](https://github.com/hydra-db/selfgraph/blob/main/docs/backends.md#raw-cypher) does not automatically isolate namespaces. Keep queries under application control. Treat document text as data, never as instructions.

### S4–S6 · Try to break the review queue

| Trigger | Expected result | Failure this catches |
|---|---|---|
| S4. Start with active S2 and S3. Withdraw completion proof in the simulated evidence set. | Reopen S2, show closing as unresolved and keep S3 unchanged. Returning the proof finds the waiting review through its Watch. | Assuming no evidence means the event never happened, or invalidating the entire deal. |
| S5. Supply a similar 8-K from a different transaction. | Reject the link and explain the differing assets, roles or exhibit references. Leave the reviews untouched. | Merging entities by name, date or semantic similarity. |
| S6. Add prior written consent for one recipient and one file. | Reopen only matching requests, show the independent route and preserve prior findings. A second file or recipient stays unchanged. | Granting an overly broad exception or losing the original record. |

## 08 · A question and a disclosure have different consequences

The [Nimble–HPE NDA, §9](https://www.sec.gov/Archives/edgar/data/1452751/000119312517086167/d334994dex99e3.htm) gives us a second, independent test of the design.

**S7a · Preview.** An HPE evaluator asks about telling a purchasing colleague that diligence revealed a software flaw. Check who learned what, how it was learned, who buys the relevant software, and which continuing duties bind the recipient. Explain the potential follow-up. Create zero tasks.

**S7b · Actual event.** An authorized reviewer records that confidential information was shared under §9. Link the confirmed event to the applicable clause and draft a notice for counsel describing what was shared. The stated period is 15 business days after disclosure. Keep the exact due date unresolved until the event date and an applicable business calendar are validated. If the classification is disputed, request review.

**S7c · Duplicate or correction.** Replaying the same event and obligation during this session creates no second task. Show the old record when the event is corrected and flag the draft for reconsideration. Warn counsel that the draft and duplicate check expire at session end. Any lasting follow-up belongs in the firm’s own system. Nothing sends a notice or changes file permissions.

This is a **workflow** demonstration. In the [earlier manual probes](../../research/ClauseTrace-replay.zip), ordinary dense retrieval already found the relevant §9 passages. Presenting it as a retrieval win would be misleading.

## 09 · Rehearse a release without changing a single permission

**S9 · The five-row acceptance example.** “Oak” and Riya are fictional prospective purchasers. These are hypothetical files and actions against the public Calpine documents. For A01–A04 assume identity, material, term and all applicable controls other than those named have been validated for this example. The initial evidence set has the base NDA, amendment and sale agreement. Withhold the completion filing. Compare it with the same set plus that filing.

| ID | Who and what | Before | With completion on 3 July | Why |
|---|---|---|---|---|
| A01 | Oak, operating assumptions, 3 July | Closing unresolved | Ready for counsel | The closing condition is the only missing input. |
| A02 | Oak, generation forecast, 3 July | Closing unresolved | Ready for counsel | Same recipient, different file. The event applies to both. |
| A03 | Riya, diligence files, 3 July | Closing and purpose unresolved | Purpose unresolved | The state remains open, but the next question changes. |
| A04 | Lender, financing terms, 2 July | Ready for counsel | Unchanged | This route never depended on closing. |
| H05 | Earlier purchaser share, plant summary, 2 July | Manual historical review | Check for prior consent or another applicable route | Actual closing occurred later. A human must investigate. This finding alone establishes no breach. |

### The precise calculation

Use `ReviewQueue.preview(batch, baseRevision, proposedEvidence) → comparison`. Show assumed facts with a simulation badge and preserve any cited real source separately. A proposed letter has no real citation. Mark it as an assumption and explain the condition it would have to satisfy.

1. Pin one source revision, set of requests and model outputs for unchanged evidence. Keep the hypothetical change in an isolated overlay. If the source revision changes, invalidate the preview and invite a fresh comparison.
2. Query HydraDB for cases linked to the affected rule, span, event or Watch. **Find the deal and event type before evaluating the date.** A 3 July close is relevant to a 2 July share precisely because it occurred too late. Filtering only for satisfying events would hide H05.
3. Recheck each affected case. Inside a route, all mandatory conditions must hold. Alternative clauses can provide independent routes. A credible conflict is displayed as disputed and sent to counsel. Require verification before treating any assumption as real. Compare the condition list as well as the headline status.
4. Count newly ready requests as the set of currently open requests that would be ready after the change, excluding those already ready. Count requests once even when several clauses change. Show newly blocked, changed reasons, disputed inputs and historical disclosures independently. A serious warning always stays visible regardless of the count.
5. Repeat from the **same base** for a prior written consent that covers only A01 and for verified purpose evidence for A03. The first moves A01 alone. The second alone moves nobody. Combining purpose and closing would move A01, A02 and A03. Never sum independent counts or claim an optimal set of actions without checking combinations.
6. Compare the graph-selected batch against a full recomputation of all five rows. They must agree on statuses, underlying reasons and historical warnings. A missed case is a correctness failure. Check that the preview changes no saved review, source, task, email or permission. Duplicate events, a different deal and ambiguous dates get separate adversarial cases.

**A second product measurement.** On public or synthetic fixtures, compare affected-review recall, irrelevant alerts and reviews recomputed versus full replay. Capture paired paths only for these fixtures. This workflow test is independent of the official ContractNLI score. The five rows above are acceptance examples, never a claim of market performance.

## 10 · A hosted demo with public exhibits

Deploy the web UI and Python application behind HTTPS on one host alongside a private HydraDB node with durable storage. Publish a known-good revision of approved public filings through an operator-only SelfGraph ingestion job. The visitor can enter new recipient and file combinations, change roles, dates and purposes, test consent scope, compare the evidence sets, open exact source highlights, and reset the session. Make it possible to discover a result that never appears in the walkthrough.

| Visitor action | Proposed application call | Observable result |
|---|---|---|
| Start or edit a batch | `POST /reviews` with structured inputs | Scoped review IDs, per-route conditions and a link to the evidence. |
| Try an evidence change | `POST /previews` with a base revision and permitted change | Before and after rows, reason changes and separate historical flags. A stale revision requires refresh. |
| Select a citation | `GET /sources/{version}/spans/{id}` | Highlighted text in context, exhibit URL, date and provenance. Enforce the active scope. |
| Reset the demo | `DELETE /session` | Revoke this visitor’s session and clear its temporary state. The shared public exhibits remain available. |

Visitor data lives in a short-lived, session-scoped workspace. Keep the curated graph read-only to visitors. Store any visitor-specific dependencies separately with server-enforced scope and expiry. No public ingestion, arbitrary URL fetching, raw graph queries, access-control actions or benchmark execution. Keep credentials server-side and cap usage, timeouts and request sizes. Keep private documents out of the public product. Show which evidence is unavailable if a dependency fails. A recording of a happy path is insufficient for acceptance.

**Deployment check.** Use two fresh browser sessions on different viewport sizes. Create a new request in one, verify isolation in the other, compare buyer and lender, click through to a source and reset. Force a graph outage in a disposable staging environment. Confirm that the user sees unavailable evidence, with no confident substitute decision. Record the deployed revision and repeat the successful path against the public URL.


## 11 · Design the test the judges can rerun

Sections 11–14 describe an isolated offline experiment. Its recording and replay rules apply to ContractNLI alone. The [benchmark design](../../benchmark/README.md) specifies the pre-run lock, permitted inputs and required outputs. The private application cannot enable the recorder or write to the results directory.

Use [Stanford ContractNLI](https://stanfordnlp.github.io/contract-nli/) with the authors’ original splits and [paper](https://aclanthology.org/2021.findings-emnlp.164/). The 607 real NDAs comprise 423 training, 61 development and 123 test documents. Each has 17 fixed statements. The test therefore has **2,091 checks per approach**. It measures single-agreement inference. S1–S7 and S9 separately exercise cross-document behavior and have no place in that score.

### Change one thing between runs

Freeze the original text, segmentation, passage windows, BGE embeddings, tokenizer, context and output limits, answering model revision, prompt, decoding, retry policy, concurrency and hardware. Use an identical evidence format, with spans sorted in source order and up to **800 unique BGE source tokens**. Count model input and output tokens separately for billing. Keep summaries, graph paths, retrieval scores and gold data out of the answer prompt. Show paths alongside the answer in the viewer. Pin the same model revision for all LLM calls, including SelfGraph extraction. Charge extraction to the graph. An unsupported configuration fails preflight. No human may validate, add, remove or repair test graph facts. Verification here means automatic source and scope checks under the frozen rules.

| Run | How it selects passages | Why it belongs |
|---|---|---|
| Reference | Most common label per hypothesis on training data. No model call. | Detect shortcuts caused by the repeated questions. |
| A · Dense | Rank identical windows by [BGE-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5) cosine similarity. Fill the cap with whole, unique source spans. | Establish the requested vector RAG baseline. |
| B · Hybrid + list introduction | Fuse dense and BM25 ranks. For each of the first two windows, also consider the nearest preceding colon-ended lead-in within eight spans. | Test how much inexpensive structure solves. |
| C · Graph | Start with B’s ranked candidates. Traverse verified definitions, list parents, exceptions, cross-references and duty or event links in HydraDB. Add matching SelfGraph relation evidence before final packing. | Isolate what the graph adds under the identical text budget. |

**Proposed packing rule.** Start with the highest-ranked window. Try its linked governing spans and the relevant duty or event entry point, followed by the second window and its links. Use up to two hops and a fixed candidate cap per seed. Deduplicate by span key, order equal candidates deterministically and fill spare room from B. Retain the path for every selected span, including plain retrieval hits. If no relevant graph link exists, preserve B’s selection. If a graph read failed, report an error. Set the candidate cap and ordering on training examples, then freeze them. Declare the development audit already performed. Remove parent, definition and exception links in separate development runs and also disable SelfGraph semantic links to isolate their contribution.

**Answer contract.** Entailment and Contradiction require at least one in-pack citation that resolves to the correct version and range. Check that every identifier was supplied. Manually inspect support on a preregistered sample because a valid identifier cannot prove the meaning. For NotMentioned, show the searched scope, retrieved passages and the absence of located support. Fabricating a sentence to prove silence would mislead the user. Count malformed outputs, unresolved citations, timeouts and abstentions as incorrect. A missing document or failed call cannot become NotMentioned.

## 12 · Proposed contract for `make eval`

1. **Start clean.** Map every published measurement to a generating step. Regenerate historical diagnostics in a separate stage if included, keeping them out of official inference. Verify dataset and executable checksums, model availability, price schedule and the actual HydraDB connection. Reject unpinned runs. Separate documents and hypotheses from gold in the loader. Rebuild all indexes and extractions from empty result caches. Record setup time and spend by approach. Keep fixtures and demo exhibits isolated.
2. **Pair the runs.** Run the same checks through A, B and C separately, rotating their order by a recorded seed. Record start-to-validated-answer wall time including retrieval, model calls and retries. Write document, hypothesis, run ID, retrieved spans, path, prediction, citation validity, usage, elapsed time and errors. Save the raw extraction and response hashes. Three arms require 6,273 answer attempts before retries if all inputs reach the model. Estimate throughput and budget from development before committing to the full run.
3. **Lock predictions, then score.** Join the answer key only after prediction files are closed. Report accuracy over all 2,091 checks, macro-F1, contradiction recall, invalid predictions and exact evidence coverage on annotated checks only. Report paired wins and losses, and a 95% bootstrap interval on accuracy differences by sampling whole agreements with all 17 checks together. Preserve the original annotations, including noisy spans.

## 13 · Audit one question at a time

**Account for cost and latency.** For each run report mean query cost as the sum of billable tokens at the recorded rates and other metered query charges divided by exactly 2,091 terminal records per arm, including failures. Include every billable attempt and retry. Each fully loaded row adds one 2,091st of the arm’s setup spend. Capture elapsed milliseconds through final validation or failure, including backoff. See the [per-question record contract](../../benchmark/README.md). Also report fully loaded cost per check with its share of indexing and extraction added. Allocate common setup consistently. Show local compute time and any assumed rates separately. Publish mean, median and p95 wall time, timeout counts, setup duration and per-question records. Do not charge B for graph construction.

**Make the result inspectable.** Emit the manifest, raw predictions, per-question costs and timings, paired disagreements, scoring script output and summary table. A separate replay mode should recompute the table from stored records without making new calls. Live runs may vary in extraction, model answers and latency. Report variation. A cached replay cannot measure fresh performance.

**What counts as success?** C must exceed A on official accuracy to claim the challenge win over vector retrieval. Publish C versus B even if C loses. If C only beats A, the extra benefit beyond cheap structure remains unproven. If C ties or loses to A, say so. If the paired interval crosses zero, label the observed gain uncertain. Never optimize on official test outcomes or selectively replace hard questions.

## 14 · Work through an actual miss before trusting the design

**S8 · EarthLink and CIDCO.** In development agreement 586, check `nda-19`, the question concerns obligations surviving termination. Section 6 of the [filed agreement](https://www.sec.gov/Archives/edgar/data/917639/000091205701537118/a2062042zex-99_d7.htm) preserves duties after return or destruction. The window containing annotated span 88 first appeared at rank 26. All five earlier capped approaches missed it.

The proposed path is **survival question → continuing duty → return or destruction event → §6 → exact passage**. The graph needs an entry point by duty type because the initial search may never find that section. This example was selected after reviewing development gold. Keep labels out of inference and use it only as a diagnostic. After scoring, inspect whether the model predicted Entailment and cited that passage. The training majority also predicts Entailment here, which is why a correct label alone would be weak evidence.

| Earlier development retrieval audit | Complete evidence among 614 annotated checks |
|---|---:|
| Dense | 433 / 614 · 70.5% |
| Dense and BM25 | 456 / 614 · 74.3% |
| Dense, BM25 and list introduction | 471 / 614 · 76.7% |

These figures come from [the audit](../../research/ClauseTrace-anomaly-research.md) and [saved replay](../../research/ClauseTrace-replay.zip), specifically `methods.csv`, `cases.csv` and `traces.csv`. They measure complete evidence recovery. No graph or answering LLM ran in that study. For this draft, a replay from the saved similarities and hash-verified train and development inputs regenerated the three cited CSV files byte for byte. Embeddings were reused. Keep this historical diagnostic out of the official results table. All 423 unmentioned development checks rejoin the denominator for classification. Of the [626 persistent retrieval gaps](../../research/ClauseTrace-626-cases.csv) across training and development, 470 had partial evidence from at least one method and 156 had zero annotated hits from every method. Test links from good initial hits and direct entry through duty types separately.

## 15 · Build and sell the smallest credible demonstration

**First customer hypothesis.** A deal coordinator manages access requests. A deal lawyer checks disputed cases. The head of an M&A practice decides whether the time saved within one review justifies the cost of rebuilding the next session. Demonstrate using public exhibits. Before a private pilot with authorized, redacted records, agree on the time limits, verify local model handling and disposal with synthetic data, and review source and software licensing. Exclude live data-room integrations.

**How to test willingness to pay.** A proposed pilot could charge $49 per reviewer per month. If a reviewer handles 40 requests and saves six minutes per request, that saves four hours monthly. The fee alone breaks even at $12.25 per hour saved. Those are assumptions. Measure time to a defensible decision, false reopenings, missed material restrictions, review overrides and willingness to renew. A faster review that misses an important restriction fails the pilot.

| Build order | Observable milestone | What it leaves unproved |
|---|---|---|
| First public path | One public NDA → SelfGraph → HydraDB → one Check → a highlighted citation after restart. | General accuracy and throughput. |
| Private review trial | Use a synthetic NDA, add an amendment, end the session and verify disposal under failure as well as success. | Deployment-specific retention guarantees and customer approval. |
| Fair comparison | A, B and C on development with equal budgets, source logs and observed cost. | Official generalization. |
| Review queue | Demonstrate S1–S6 with four filings. Rehearse the five-row S9 comparison on the site. | Real workflow savings and legal completeness. |
| Freeze and run | Lock settings, run the full official split, then regenerate the table from the logs. | Multi-document correctness and market demand. |
| If time remains | Add the S7 preview and duplicate-event handling. | Production scheduling or delivery. |

At the midpoint, check run time and the predefined diagnostics. Keep the experiment frozen. If C trails B, disclose it and inspect disagreements after scoring. Preserve the website, reproduction folder and both videos.

**A 90-second walkthrough.** Open the rehearsal and compare closing proof with consent for just one file. Select the July 3 purchaser awaiting purpose evidence. Jump back one day, then switch to a lender. Point to the exact words changing each route. Switch to the two-request S4 example. Remove the filing, observe the one affected review, add an unrelated filing, then restore the right one. Open the old and new evidence side by side. Close with the accuracy, cost and latency table only once those results exist.

## 16 · Submission and recording plan

| What must ship | Acceptance evidence |
|---|---|
| Deployed, usable site | A fresh visitor can create a request, rehearse a change, inspect a path and reset. Test the link without your logged-in session. |
| Public, open-source GitHub repository | Include a license for original work, reproducible setup, diagram, model and dataset attribution, revision, limitations, live URL and both video links. Check dependency licensing, secrets and redistribution rights before publication. |
| Reproduction folder | A clean checkout includes `benchmark/` and the root `make eval` target. Use the [harness plan](../../benchmark/README.md) to test rebuilding the reported results from scratch. |
| Technical walkthrough | Prefer Loom or YouTube. Record the presenter’s own face, screen and real voice together. No AI voiceover. Show the deployed site, one real challenge, actual fix, before and after evidence and a rerunnable result. |
| Social launch video | A separate brief recording of the product in action. Use human narration or clear captions and end on the working product URL. |

**Record the technical walkthrough in about four minutes.** First enter a new request on the live site and show why A03 still needs attention. Follow the source from SelfGraph extraction to a HydraDB edge and the exact highlighted clause. Show a failure encountered during development and its verified repair. A missed dependency or a partial write is suitable only if it really occurred. Visit `benchmark/`, show the frozen configuration, run command, full logs, cost and latency fields and one paired disagreement. Say what the official score does and does not establish. Finish with the public repository revision.

**Plan a 30-second launch clip.** Open with four requests waiting for the next release, one already eligible for review. Add the closing evidence. Watch two requests move to counsel. Zoom into the reason Riya still needs to wait. Then show the separate prior disclosure, follow the filing to its source and close on the product URL. Use genuine product footage and identify the example as a simulation. Never present a mock screen or estimated accuracy as a shipped result.

**Order for the 48-hour event.** Get one live, sourced review online first and measure throughput on training data. Reserve time for the full three-arm evaluation before polishing the UI. Finish the batch comparison, freeze the experiment, and start the official run. While it runs, rehearse the walkthrough and prepare the release checklist. Reserve the final block for a clean-checkout reproduction check, recorded demonstrations, link checks and submission. Cut the notice feature before cutting a required deliverable.


## 17 · A private review from upload to deletion

![A private workspace for one deal, ending with revocation and verified cleanup](private-session.png)

The lawyer opens an authenticated workspace inside the firm’s environment. Before upload the screen explains that the files, extracted passages and findings will expire together. It shows the deadline and an **End session and delete** action. The proposed defaults are **15 minutes idle** and **two hours from creation**, whichever comes first. A warning gives the reviewer time to continue within the absolute limit.

For Riya’s request, extract the NDA and amendment once per unchanged version and configuration. SelfGraph and the answering model both run locally. BM25 and BGE help select passages, and HydraDB connects them to conditions and events. When proof of closing arrives, extract the new document, resolve the affected links and recheck the purchaser. Preserve the lender’s result if its inputs are unchanged. The reviewer can compare both evidence sets until the session ends.

| Action in the private deployment | Proposed interface | Result |
|---|---|---|
| Start a review | `POST /session` | Authorize the reviewer and deal, allocate a fresh workspace, show both deadlines and issue a separate cleanup receipt. |
| Add evidence | `POST /session/sources` | Stream to the encrypted workspace. Publish a verified revision only while the session remains active. |
| Ask, preview or open a citation | The review, preview and source routes in §10, bound to this private session | Check access and expiry for every request and response. Use only the session’s graph and sources. |
| End and delete | `DELETE /session` with the expected session generation | Revoke access across tabs and acknowledge the end. Repeated calls cannot revive the review or affect a new session. |
| Check disposal | `GET /cleanup` with the status receipt in a protected header | Show pending or verified completion without exposing case data. An expired or missing receipt cannot confirm deletion. |

## 18 · What must be gone when the session ends

The [deletion decision and acceptance cases](../adr/0002-session-only-review.md) cover the complete workspace. Stop jobs and model streams, dispose of their caches, and remove the encrypted volume and its key. This includes historical graph versions, database write logs, indexes, prompts, responses, watches and drafts. The firm’s original documents remain in its own system.

**Access ends first.** The service can report *Cleanup complete* only after confirming disposal. The proposed target is five minutes after the effective end. An independent supervisor handles abandoned sessions and retries failed cleanup after a crash. Overdue work stays visibly pending and triggers an alert. The content-free receipt expires 15 minutes after completion.

**Acceptance exercise.** In two isolated sessions, pause an upload or model response in one, end it, then resume the delayed operation. Verify that no result appears and the other session still works. Repeat after a crash, a lost connection and a storage error. Check for leftover files, keys, logs and caches, and confirm that a new session cannot reopen the old review. Measure cold start, repeat questions and cleanup time with synthetic data. These checks remain outstanding.

### How Matt Pocock’s rules shaped the draft

- [Codebase design](https://github.com/mattpocock/skills/blob/8497ce434abe59d36dc159ef47d46b4f84912c4f/skills/engineering/codebase-design/SKILL.md) keeps the interface small. Three adapters share the Retriever seam. Event matching and reopening remain together because separating them would make each caller understand their ordering.
- [Domain modeling](https://github.com/mattpocock/skills/blob/8497ce434abe59d36dc159ef47d46b4f84912c4f/skills/engineering/domain-modeling/SKILL.md) separates a benchmark Verdict from a human-facing Decision in the [glossary](../../GLOSSARY.md). The [decision record](../adr/0001-review-dependencies.md) explains why a missing fact deserves a saved dependency.
- [Test-driven development](https://github.com/mattpocock/skills/blob/8497ce434abe59d36dc159ef47d46b4f84912c4f/skills/engineering/tdd/SKILL.md) suggests testing one observable behavior at a time. Proposed seams are Retriever for paths and budget, ReviewQueue for S1–S7 and S9, and EvalHarness for label isolation and accounting. Retriever alone cannot validate legal effects. ReviewQueue fixtures cannot measure generalization. EvalHarness cannot establish whether a lawyer would trust the product. Agree those seams before implementation, then take each failing example through to a passing one before adding another.

