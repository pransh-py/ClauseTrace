# Release verification

## What was exercised

The public gateway and development server have independent session stores and graph credentials. Browser checks exercised two widths, the closing and wrong-deal branches, the seven alternatives, the state before and after applying a revision, a new recipient, a source excerpt, history, a duplicate disclosure and disputed date, cross-tab end and an in-flight refresh. A separate layout inspection covered 320, 390, 768, 1024 and 1440 pixel widths. The actual HTTPS route was checked from a new Chromium profile at both desktop and phone sizes.

The local claim check marked a statement about potential purchasers unresolved in the selected excerpts even though the amendment contains relevant language. The report presents the unmodified model label and all searched passages. The rule-based queue is deliberately separate from this model output. No manual correction enters evaluation.

The earlier interface ended its design check with 21 unresolved findings. The subsequent full redesign introduced a public overview and rebuilt the queue, evidence path, document reader, claim comparison, notice log and benchmark page. The metrics below refer to the redesign.

The full Standard Terms view uses a separate pinned Common Paper source. Its three sample claims each produced two distinct passage sets across the three retrieval methods. All three were unresolved by the model during this check. Neither example labels nor interactive data enter the frozen experiment. The page now runs all three answer calls independently. The HTTPS test at 1440 and 390 pixels verifies each label, source path, timing, citation and original clause link. The two examples involving disclosure and backups remained unresolved for all three methods. An additional check quoted the termination sentence verbatim. All three cited passage 10. The graph used 19 passages and both controls used 21. These are interface checks on public terms and do not measure benchmark accuracy.

In a dedicated Compose project, stopping HydraDB made the live browser request return HTTP 503. The queue disappeared and the app displayed Review paused. The restored node served the original graph and the reconnect action restored the queue. The test does not interrupt the user-facing database. Run `make outage` with ports 8036 and 17692 free. Evidence is in `.local/outage-locked.png` and `.local/outage-recovered.png`.

## Failure, repair and replay

Images are local, ignored evidence. They contain only public or synthetic records.

| Trigger and outcome | Cause and changed paths | Exact replay and evidence |
|---|---|---|
| Send a notice with an unknown request ID. HTTP 422 still left a draft and advanced the revision. | Validation happened after the mutation. `clausetrace/web.py` now checks request scope first. | Same invalid body returned 422 with no draft or revision change. See `.local/before.png` and `.local/after.png`. |
| End an active session with an empty DELETE. HTTP 413 left it readable. | The length check rejected a missing header on a bodyless request. `clausetrace/web.py` handles the empty DELETE explicitly. | DELETE returned 200. The following status check returned 401. Same image pair and `tests/test_sessions.py`. |
| Deliver the refresh response from a second tab after it has received the end event. The old desk reappeared. | An older browser request could unlock the view. `clausetrace/static/desk.js` invalidates outstanding requests and rejects late responses. | The interception in `tests/browser.cjs` left the review locked. See `.local/race-before.png` and `.local/race-after.png`. |
| Open the historical case and press its filing immediately over HTTPS. The citation never opened. | Click handling waited on background session activity. `clausetrace/static/desk.js` records selection activity without holding up the next click. | The same remote journey reached the highlighted quote and provenance. See `.local/remote-before.png` and `.local/remote-after.png`. |
| Start an isolated read-only node with only data and scratch writable. The node exited before serving Bolt. | A separate SlateDB cache path needed a writable filesystem. `scripts/isolation.py` mounts a volatile cache. | The startup replay and the two-workspace trial passed. See `.local/volume-before.png`, `.local/volume-after.png` and [scope limits](PRIVATE-LAB.md). |

Early training probes also exposed multi-digit citation tokenization and excessive memory from full prompt projections. The implementation constrains each digit to an existing slot, processes the prompt in blocks and projects the final hidden state. These changes preceded the protocol lock.

## Session response during live inference

On 13 December 2026 a disposable application, independent HydraDB project and warmed public Common Paper index received one claim. At +500 ms it received a status request for another session and DELETE for the session asking the question. The original synchronous model and embedding work occupied the ASGI event loop for seconds. Status and DELETE took 3,911.0 ms and 3,909.6 ms in that trial. The late answer returned 401 without a result.

In `clausetrace/web.py`, a dedicated single thread and asyncio runner own the model and both public inference graph connections. The application still admits only one model job at a time. Cancellation leaves the slot occupied until native work exits. Replaying the same isolated trigger took 3.2 ms for status and 2.3 ms for DELETE. The claim finished with HTTP 401 and no answer. These are individual observations on a shared machine. Run `make responsiveness` with 8037 and 17693 available. See `scripts/responsiveness.py`, `tests/test_sessions.py`, `.local/revoke-before.png` and `.local/revoke-after.png`. This change leaves the frozen standalone evaluator untouched. Its cooperative timeout cannot preempt native inference.

A second replay held a completed browser response until the visitor tried to end the session. The original busy state blocked the end dialog. `clausetrace/static/desk.js` now prioritizes end, close and confirmation while a claim is pending and invalidates outstanding operations before sending DELETE. The same-tab replay in `tests/interrupt-claim.cjs` stayed closed after the late response. See `.local/tab-before.png` and `.local/tab-after.png`.

## Release integrity

`scripts/package.py` originally accepted synthetic reports with an empty checksum map, a summary from a different run or a duplicated ledger record. It only checked hashes that happened to be listed. The replay now rejects all three, requires the complete checksum inventory including the workflow audit, and writes a replacement archive only after validation. The control report passed both times. See `.local/package-before.png` and `.local/package-after.png` with regression cases in `tests/test_package.py`. A checksum demonstrates consistency with the supplied artifacts. It cannot authenticate their author.

The local disagreement viewer was exercised with the development split at desktop and phone sizes. It receives a fresh scoring replay, uses text nodes to display source words, and needs no external requests. It stays out of the source package. The template contains no records.

## Benchmark boundaries

The experiment is indexed by `benchmark/protocol.lock.json`. Public front-end, operations, packaging, synthetic tests and post-score report rendering can evolve independently. The registered file hashes cover the full inference and scoring path. The experiment runs on an Apple Silicon host shared with the deployed preview. Elapsed times can reflect contention. A clean-install training check shared the machine during the interrupted attempt. Preliminary development checks on two agreements were diagnostics only. The public fixture and exploratory retrieval study are excluded from official answer accuracy.

## Interrupted attempt

On 13 December 2026 an interrupted terminal session stopped the first test attempt after 2,334 of 6,273 predictions. There was no seal or score. Its unscored file is retained locally under `official-01`, with SHA-256 `c8b11aa3daa4358db583cf94c8f12f788994bf9b5616970e4070d1a79e667c21`. No partial records were reused or graded.

The complete replacement, `official-02`, started at 21:47 IST with `make eval` and a fresh directory. The predeclared protocol SHA-256 was `f60c198c963f51c7ba37d5a6fba338088f907af9b016e324da41fd6f32dd8374` in both attempts. The run manifests differ only in ID and preparation hash. Preparation records differ only in elapsed time. There was no selection between completed trials. The Makefile calls the report renderer and separate public fixture audit after scoring.

## Revised public interface

The anonymous homepage reads the five fictional requests against the same public graph as the desk. It does not allocate, refresh or read a visitor session. Choosing a request opens its ID in the viewer’s current session. That session can have different assumptions from the fixed closing example. The verified summary pages read only aggregate exports validated against the checksums and prediction inventory. A missing publication produces a protocol-only state.

The first redesigned homepage transferred all linked styles without compression. The isolated HTTP probe requested the HTML and each of its nine stylesheet URLs with gzip enabled and no cookies. The static mount did not negotiate compression. It transferred 281,226 bytes, over the 250 KiB budget. Wrapping the static mount alone in Starlette GZipMiddleware in clausetrace/web.py reduced the identical nine responses to 79,437 bytes. Decoding and concatenating in source order gave 65d394d043dc8c9b07fa040f6a74a66231107baf77a1e5f97c721ca180e60b0b in both cases. These are point-in-time measurements before later visual refinements. The tests/test_sessions.py regression compares gzip and identity responses and checks that the page itself stays outside the middleware. Isolated evidence is retained locally at .local/styles-before.png and .local/styles-after.png. This HTTP probe excludes the deferred timeline stylesheet. The full browser measurement includes it.

## Interface checks and interpretation

The redesigned homepage passed the finish gate on 14 December 2026. It recorded 17 warnings and one reviewed waiver. The checker interpreted eight mobile footer links as text over a moving image. The screenshot shows a solid background, and the computed foreground #242321 over #e8e8e3 gives 12.77 to 1 at full opacity. The timeline's actual mid-transition contrast issue was corrected by preserving opaque text under the moving cover. No design runtime files were modified. The five-size stress layout reported no findings at 1440, 1024, 820, 768 and 390 pixels. The copy linter returned zero failures or warnings. The gate covered the homepage. Separate tests exercise the working application.

For the workspace, tests/overview.cjs follows a historical request from the homepage, checks that the correct evidence is selected, expands the supporting language for another request and switches to the original filing. tests/browser.cjs covers changes to purpose, consent, dates, revisions, disputes and session revocation. tests/terms-browser.cjs verifies the live Qwen answers against each method's actual selected text and the linked line in the original public instrument. tests/interrupt-claim.cjs checks that a late response cannot restore a closed review.

The authenticated release step is outside this source package. Temporary preview access does not guarantee hosting uptime. Use only public data and keep the browser captures, camera recordings, credentials, model weights, raw benchmark inputs and local inspector outside the source archive.

## Public overview transport

A clean browser context loaded the correct page locally. Over the temporary HTTPS route the same anonymous preview POST failed with HTTP 413 and the five-row preview was empty. The empty request had no usable length at the gateway. A separate local request-body check reproduced the empty payload. The server requires a declared length on writes. The client in clausetrace/static/overview.js now sends an explicit two-byte JSON object with credentials omitted, without relaxing any server check. The same public browser request returned HTTP 200 and five rows. The request body and response status are covered by tests/overview.cjs. The relevant public information screenshots are kept under .local/overview-before.png and .local/overview-after.png. This request-only change followed the homepage visual gate and changed no layout or rendering.

The final paired screenshot review caught a narrow-screen regression in the saved status. A 390-pixel reproduction showed that the earlier assessment was hidden for A03. The responsive status cell now keeps the saved label under each changed status while preserving the desktop comparison columns. tests/browser.cjs asserts that the previous A03 assessment remains visible.

## 14 December 2026. Public answer validation and disposal

Before changing the API, `python -m tests.probe_disposal` exercised FastAPI through TestClient with a disposable graph stub, a deliberately malformed answer and a second claim held during deletion. HTTP 200 returned a bogus label. Deletion blocked the late result but removed only the registry entry, leaving six rows, one revision, one notice and one consent on the retained object. Neither test used customer data or the live service.

The public paths in `clausetrace/web.py` and `terms.py` now use `validation.py` to verify the label, source bounds, citation, passage order, retrieval path, source budget and timing before returning any result. `review.py` releases held collections in place. Explicit revocation, janitor, request-time expiry and service shutdown share that disposal path. The same trigger returned HTTP 503 without a label and zero entries in all four collections while the claim was still running. The late response remained HTTP 401. See the local ignored captures `.local/overnight/before.png` and `.local/overnight/after.png`. The new regression file had 33 failures and one existing safe behavior before repair. All 61 cases across `tests/test_review_boundary.py`, `test_sessions.py` and `test_terms.py` passed after repair.

This addresses application references, not erasure of retained interpreter buffers, native inference caches, swap, backups or network copies. Only public sources and fictional input are supported. The existing deployed process was not changed.

## 14 December 2026. Public graph consistency

A local API adapter replayed valid public extraction with 11 deliberately inconsistent read or reverse traversal results. The original check compared relation IDs as a set and validated the excerpt in isolation. That allowed a changed recipient or a substituted excerpt to retain the same identifier. The unmodified, malformed and recovered reads all returned five decisions with HTTP 200.

The DealLedger in `clausetrace/exhibits.py` now records each relation's endpoints, kind, revision and complete typed metadata at insertion. The read verifies this record, the current flag, namespace, row count and exact source boundaries. Each query in the reverse walk must also agree with the original links. `scripts/durable.py` carries the same insertion records across its disposable restart. The HTTP replay in `python -m tests.test_deal_snapshot` withheld all 11 malformed replies with HTTP 503. Valid requests before and after each sequence returned five decisions. See the local ignored pictures `.local/overnight/graph-before.png` and `.local/overnight/graph-after.png`.

The synthetic probe controls database replies to test application behavior. It does not establish that HydraDB generated faulty data. A separate real SelfGraph and HydraDB exercise with 20,480 review checks matched the saved workflow JSON byte for byte. Consistency with the written links does not establish the correctness of the public extraction grammar or authorise sharing.

The disposable graph restart in `make durable` also passed with the strengthened readback. The test checks the saved typed links, quote offsets and hashes after a container restart.

## 14 December 2026. Gateway access to the Review brief

The direct localhost route served the new workspace files. The separate demonstration gateway in `clausetrace/edge.py` accepted the older assets prefix only. `python -m tests.test_edge` parses the real desk HTML and replays each linked script, stylesheet and preload through a disposable loopback gateway adapter. The two files under `/workspace/` returned HTTP 404. Their exact paths now return 200 with JavaScript and CSS content types while a third unknown path still returns 404. The original origin and rate checks passed. The local evidence is in `.local/overnight/edge-before.png` and `.local/overnight/edge-after.png`. This exercise did not restart the public preview.

## 14 December 2026. Preview at the revision limit

`python -m tests.test_capacity` fills one synthetic session to 24 requests and 60 alternating closing revisions. It issues an actual preview through TestClient. Every response used to repeat all historical rows and complete paths, even when a decision was unchanged. The original 4,544,019-byte response took 172.0 ms in a single local observation.

The session now keeps changed request IDs and indices into a per-session list of complete, versioned assessments. Identical paths share storage. The browser reuses the immutable request identity and the archived assessments. It never recalculates a historical result from current switches. The API fields for revision rows have changed. The current workspace reads the new form at both entry points. The replay returned 211,788 bytes and took 13.7 ms with all 60 revisions still available. The size reduction was about 95%. These timings include the test adapter, exclude the network and use no model. They are not benchmark latency.

Changed paths are `clausetrace/review.py`, `web.py`, `workspace/brief.js` and `scripts/package.py`. API tests compare full archived paths to the original previews, including exact citations and versions, and verify they are cleared at session end. Desktop and phone Chrome reopened the earlier A01 comparison. Local ignored evidence is in `.local/overnight/load-before.png` and `.local/overnight/load-after.png`.

## 14 December 2026. File review, counsel note and source checks

With a fictional purchaser requesting the forecast workbook on 2 July, adding only prior consent to the saved review produced a misleading handoff. It printed the unsatisfied closing and purpose requirements as links in the consent route. The underlying rehearsal retained two routes. The handoff had flattened the complete step list. In the same browser probe, leaving an in-flight preview for Sources produced a focus error when the delayed reply arrived.

The repeated trigger in `node tests/product-integrity.cjs` now receives only prior consent on the primary branch. The unverified representative conditions remain separately visible, with their own citations and explanations. The API in `clausetrace/handoff.py` uses the verified relation, state and chosen route to group the paths. A missing role can cite the same clause without establishing consent. `workspace/review.js` checks the initiating dialog and session before applying a late preview. `workspace/counsel.js` and `brief.css` expose the branches and retain excerpt bounds, source versions, digests and links in print. Earlier and later captures under the ignored `.local/overnight/ux/` folder are `consent-before.png`, `consent-after.png`, `navigate-before.png` and `navigate-after.png`.

The 1440, 390 and 320 pixel exercise in `tests/product.cjs` starts with a local search, checks a zero-result reset, scopes purpose to one request and separately records hypothetical consent. It checks a historical disclosure, saves twice, opens the original archived quote and revokes the note from a different tab. A synthetic extra lender request required three clicks through Choose requests and two using the scoped preview. The input, saved revision, single API call and sole newly ready request A06 matched at both 1440 and 390 pixels. This does not measure human time saved. On desktop the automated check replaces the native print prompt and verifies Chromium's print rendering. The operating system print dialog is outside this test.

The Common Paper checker keeps the three original model readings. The separate review panel searches the text for English qualifications in returned sections or via actual QUALIFIES edges. It displays up to eight source-ordered candidates, sorted for display by shared words weighted inversely by passage frequency. The template's written-notice condition and backup exception appeared with the exact original lines. Both live sample readings were unresolved in all three methods even though the corresponding text was present. The hints are incomplete and can be irrelevant. No cue changes a model's answer, evidence budget, path or score.

## 14 December 2026. Seven-option comparison

`python -m tests.test_comparisons` runs the same controlled additions for five and 24 fictional requests. The old menu built seven complete rehearsals, evaluating the unaffected bank seven times. `clausetrace/review.py` now calculates pending requests once and reuses each distinct per-request readiness result for this menu only. No decisions are cached across API calls or graph reads. Identity and conditions still come from the same validated snapshot. The original full computation is the comparison in `tests/test_comparisons.py`. All seven options agreed over 4,096 base and trial combinations, plus three 24-request cases.

| Requests | Rule evaluations before / after | Median comparison time before / after | Median full local HTTP preview before / after |
|---|---|---|---|
| 5 | 59 / 11 | 0.334 / 0.108 ms | 15.124 / 13.867 ms |
| 24 | 216 / 36 | 0.999 / 0.213 ms | 18.091 / 16.579 ms |

The first measure used a local test ledger and 201 timed trials per size after five warmups. The HTTP control used four warmups and 31 measured requests against an isolated local graph and an empty saved evidence set. The seven gains remained 2, 1, 0, 2, 3, 1, 3. The HTTP results include graph reads and response serialization. These are single-machine observations with scheduling noise. They do not measure ContractNLI latency or reviewer productivity. See local ignored captures `.local/overnight/compare-before.png` and `compare-after.png` and the two HTTP logs there.

## 14 December 2026. Full batch and stale export

`node tests/batch.cjs` builds a fresh queue of 24 fictional requests. Two requests name the same recipient and file on different dates. Proof scoped to A06 must leave A07 on hold. Four disclosures remain under manual review. The script exercises a 25th request, long unbroken fields, literal markup, a filtered queue, a 24-entry note and an out-of-band save before a print attempt. A separate local PDF inspection found all 24 identifiers and six SHA-256 references across the five-page batch note.

The server already refused stale versions. However, on a long note the initial browser error remained below the fold while the outdated note and print control stayed onscreen. `clausetrace/workspace/counsel.js` now removes the unverified note and offers a deliberate reload of the saved revision. Repeating the stale attempt at 1440, 390 and 320 pixels opened no print prompt, hid the draft, showed the error and loaded revision 21. Local ignored captures are `.local/overnight/ux/stale-before-1440.png` and `stale-after-1440.png`. This is a safeguard in the application flow. It cannot prevent independent browser capture or retract earlier copies.

## 14 December 2026. Concurrent handoffs and local HTTPS

`make team-lab` gives six independent synthetic coordinators an A06 request. The identifiers intentionally overlap while the recipients, files, roles, dates and per-file evidence vary. The script starts a loopback application, creates its own volatile graph, checks 17 simultaneous rounds at one-minute intervals, replaces three sessions after eight rounds, and ends the remaining six at the end. It presents both original credentials again after each revocation. An independent check calculates A06 readiness and checks each cited URL, excerpt, bounds and digest against the public sources. For a shorter run use `python -m scripts.team_lab --quick` with the project environment.

All 102 notes matched over 960.15 seconds. The median note request took 21.71 ms and the maximum 31.35 ms on this local run. All nine retired sessions were refused. The elapsed time includes deliberate waits. The individual note timings exclude those waits and the script contains no model call. This tests overlapping application sessions under a small controlled load. It cannot establish enterprise throughput or isolation of private documents. The ignored log is `.local/overnight/team-live.log`.

The local HTTPS probe used a fresh source extraction, separate credentials, a temporary self-signed certificate on loopback and a disposable database. It simulated the gateway's required upstream headers. Direct access without those headers returned HTTP 403. At 1440 and 390 pixels Chrome loaded an anonymous homepage, obtained a secure, HttpOnly, SameSite Strict session cookie on entry, showed the scoped proof and five-request note, ran the three actual public NDA readings and ended the session. The resulting cookie jar was empty. This was a local gateway exercise with a temporary certificate trusted for that browser context only. No public DNS, third-party proxy or deployment was involved. The temporary service, key files and volume were removed. Local screenshots are in `.local/overnight/gateway/`.

## 14 December 2026. Additional browser engines

The optional `make compatibility` journey ran in Chrome, Playwright WebKit 26.5 and Playwright Firefox 153.0 at 1280, 390 and 320 pixels. Each opened the review by keyboard, restored focus on Escape, searched by recipient, previewed one person's purpose, opened the five-request note, followed the earlier disclosure to the filing and ended the session. All nine journeys passed. The phone-sized WebKit contexts enabled mobile and touch emulation. This is desktop automation and leaves real-device touch behavior, assistive technologies and the native OS print dialog unverified. Local results are in `.local/overnight/compat-1.log` and screenshots in `.local/overnight/compat/`.

## 14 December 2026. Product trace in the judge notebook

`scripts/review_trace.py` builds a fresh SelfGraph ledger, reads eight relevant links from the four public sources and checks the reverse role traversal. It emits only deterministic public identifiers, source excerpts, ranges and fictional request outcomes for two scenarios. There is no session generation, browser cookie or model call. `make review-trace RUN=benchmark/results/new-review-trace` writes a new public-review.json. A fresh `make eval` also generates this separate product illustration alongside the existing exercise. It does not change the official scorer, questions or denominators.

The notebook pins the public snapshot, validates its source bounds, walks the incoming relations and verifies two files with the same recipient that diverge when consent applies to just one. The independent published question ledger remains intact. The original arithmetic and negative-control checks still run. `tests/test_public_trace.py` verifies repeatability under a reordered graph response, checks the expected file outcomes and rejects an incorrect role or corrupt range.

## 14 December 2026. Withdrawn filing and a scoped alternative

After saving the July filing and A03's assumed purpose, remove that filing from the preview. Give only A01 assumed prior written consent. Filter the screen to Oak Partners and prepare a note. All five requests must still be present. A01 has a changed basis. A02 and A03 need proof of closing, A04 retains the lender route, and H05 remains a prior disclosure for manual review. The preview must not change the saved revision.

The first printed note occupied three A4 pages. Only A04 was on page two because the citations had a forced page break. `clausetrace/workspace/brief.css` now keeps citations together when space allows and lets them follow the final request. The same Chromium preview used two pages with identical text after whitespace normalization and the same link targets. The other five-request and 24-request controls retained all requests, six versioned excerpt references and their links to four filings. Their respective page counts remained two and five. Printer settings and font availability can change pagination.

Run `node tests/product.cjs` and `node tests/batch.cjs` with the local setup in the runbook. The product test covers the two Oak files and the printed source section. The ignored evidence is in `.local/overnight/final/print-before/withdrawn-note2.png` and `.local/overnight/final/print-after/withdrawn-note2.png`. A separate end-to-end check used a desktop and phone-sized tab in one browser context. Both showed the same prior saved revision before the update and identical notes for revision 3 afterward. This checks a single temporary session. It does not provide multi-user document sharing.

## 15 December 2026. Uploading an agreement and its amendments

**APPROVE for supervised local use with public or redacted material only.** No public or confidential upload clearance. The reviewed source fingerprint is `c77f1d447d13fafcc2674d3330e05c228f1b25aab7e76909a8214d00581f5ff4`. The checkout had no Git HEAD. This is the SHA-256 of 188 sorted package entries from `scripts.package.entries(True)`, excluding this self-referential verification document. For each entry concatenate its UTF-8 path, a zero byte and its binary SHA-256 digest. The fingerprint covers the existing sealed results. It does not cover ignored runtime state.

Follow [the agreement guide](AGREEMENTS.md) for exact commands, source links, hash requirements, data limits and review instructions. The local upload service uses `clausetrace/web.py`, `local_review.py`, `volatile.py` and `contract_worker.py`. Confirmed that `agreements.py`, `contract_graph.py` and `contract_reader.py` derive source links from the documents. The upload backend contains no branches keyed to the parties in the examples. The UI entry points in `static/desk.js` and `static/overview.js` lead to `workspace/agreements.html`, `agreements.js` and `agreements.css`. Formats and local OCR use `requirements-agreements.txt` and `scripts/LocalOCR.swift`. Makefile targets and the source archive allowlist are separate from the sealed benchmark.

### What failed and what changed

The following paths are relative to the ignored local evidence folder `.local/agreements/`. The API client screenshots show actual responses or retained command output. For the two public filing examples with earlier logs, the screenshot was rendered from the recorded output after collection. Identifiers are per review. Public text and session credentials are omitted where unnecessary.

| Trigger | Cause and replay | Before and after images |
|---|---|---|
| Upload an original and a replacement of section 3 | The earlier demo did not expose an upload API. The new opt-in service accepts the two sources, applies the 60-day clause on the effective date and closes the review. | `before.png` and `after.png` |
| End review A during inference while B has a different document of the same name | A second stdout consumer competed with the pending read. The close path in `local_review.py` now waits for the worker to exit. Cleanup changed from 202 pending to 200 confirmed. Interrupted and stale calls got 401. B returned 200. | `close-before.png` and `close-after.png` |
| Ask about sharing design files with an outside contractor | General QA selected an internal use restriction. The file-request form now asks for disclosure evidence and the reader filters notice-only matches. When the model declined, a separate search result led to the consent clause with a manual check. | `share-before.png` and `share-after.png` |
| H&E hiring question | The initial blind parse missed the date and could confuse a recital with an instruction. Separate recitals and operative changes. Flag the questionable citation to 17, apply only 8 and keep 7, 9, 13 and 17 active. The retained image pair shows the subsequent reader change from no answer to citing the hiring text after separating the instruction from its body. The very first recital failure has no separate screenshot. | `hiring-before.png` and `hiring-after.png` |
| Vocus letter | The first pass found no effective amendment date and one unidentified edit. Recognize ordinal signature dates, verbs before the target and sentence-level changes. Replay applied changes to 3, 5 and 10 while keeping the attachment warnings. | `letter-before.png` and `letter-after.png` |
| Apellis signed letter and amendment | The opening date followed an address and the signature referred back to the date above. The first pass left three changes pending and included the attachment under section 23. The parser now links the dated heading to the signed reference and ends section scope at a closing or standalone exhibit heading. A page ornament alone must preserve section 13 across the page. | `fifth/dates-before.png` and `fifth/dates-after.png` |
| Replace a quoted phrase absent from the original | The second occurrence of “the phrase” after “with” bypassed the old quoted substitution check. Require a unique match in the target for that form as well. Replay now marks the edit for review. | `fifth/quote-before.png` and `fifth/quote-after.png` |

### Live checks

`make test` passed 275 tests. `make check-agreements PORT=8047` passed 37 included tests and a separate browser flow. `tests/agreements.cjs` exercises uploads, historical dates, source inspection, search and ending the review. Desktop and mobile layouts were inspected at widths ranging from 320 to 1440. An additional browser run selected an original and two amendments in reverse amendment order, searched the backup exception and reviewed the contractor request. A locally generated digital PDF and an image-only PDF with Vision OCR both linked to a DOCX amendment. These are format smoke tests. The public filings below were tested as text. Neither layout fidelity for arbitrary documents nor general OCR accuracy was measured.

`make agreement-replay PORT=8047` verified every text hash, source offsets, dates, day-before exclusions, applied targets, edit types and selected earlier-text invariants. It then ran the two-workspace shutdown test. After the final run there were no remaining labeled review containers or temporary review credential directories. This establishes the observed cleanup on a running host. Power loss, physical erasure and host-level copies remain unverified.

| Public filing pair | Passages | Graph relations | Applied sections | Expected phrase in retrieved set | In lead quote | Upload seconds | Question seconds |
|---|---:|---:|---|---|---|---:|---:|
| LogicBio and Alexion | 115 | 443 | 4, 6.4, 7, 8 | Yes | Yes | 1.41 | 18.80 |
| DICE and Lilly | 63 | 175 | IX(a), VI | Yes | Yes | 1.29 | 8.39 |
| H&E and United Rentals | 117 | 288 | 8 | Yes | Yes | 1.56 | 9.36 |
| Vocus and GTCR | 125 | 338 | 3, 5, 10 | Yes | No | 1.29 | 6.33 |
| Apellis and Biogen | 142 | 308 | 12, 13, 23 | Yes | Yes | 1.27 | 5.78 |

These are single observations on this Mac with other test activity. The first question in a fresh review can load the model. The process uses local inference without a metered API. Electricity and hardware cost were not measured. The exact CLI output is in `.local/agreements/verified-five.log`.

LogicBio and DICE informed development. H&E and Vocus were first tried without fitting to their text. The last pair was selected after those four passed. Its expected dates, targets and term question were written before the initial upload. It found the three targets and selected the amended term on that first try but could not apply the changes without date confirmation. The table shows corrected replays. All five cases are now regression examples. The 13 targets only cover the specifically checked changes. The five reader checks look for an expected phrase. The Vocus lead quote missed the requested 24-hour delivery requirement. Related conditions, schedules and the complete legal effect require human verification.

The official ContractNLI comparison remains below the hackathon accuracy bar. `make audit` matched the original comparison lock `f60c198c963f51c7ba37d5a6fba338088f907af9b016e324da41fd6f32dd8374`. No new official evaluation or release was performed.

### Interface check

GATE: OPEN 11 (rounds used up)

No waivers. The retained report is `.local/agreements/taste/gate-final.log`. The software form uses the existing warm paper background, dark ink and gold selection color for a readable document workspace. Funnel Display, Funnel Sans and DM Mono carry over from the product. A small entrance transition introduces the picker. The voice uses functional verbs and short verification instructions. There is no sales copy, marketing scene, staged product shot, coined name, invented client, customer contact form or asset stand-in. A canonical public upload domain was deliberately omitted.

| Finding | Count | Remaining issue |
|---|---:|---|
| text-only | 1 | No illustration in the upload area |
| copy-actions | 1 | Original, amendment and submit are three distinct controls |
| moment-none | 1 | No separate promotional interaction |
| hero-screen | 1 | Compact picker ends above the fold |
| section-height | 1 | Picker starts below the header |
| container-edges | 5 | Picker width, header edges, wrapper structure, skip link and file hints differ from the landing page grid |
| hero-fold | 1 | Upload section is inset below the navigation |

Three warnings remain. The amendment control is optional, sharing metadata is omitted for this local route, and both document fields are file selectors. The checker recorded no errors or findings in the intermediate width sweep or at 320 pixels. No separate performance, complete accessibility or reduced motion audit was performed. Browser behavior and the disclosure limits were given priority over the landing page conventions.

## 15 December 2026. NDA amendments, same-ten replay and ten unseen cases

**REQUEST CHANGES** for autonomous contract review on revision `9029864ca2c763ce655be1b0493a3e1136a0e8aee9d5bdb6917ca22a7db7c1fb`. The 191-entry revision fingerprint excludes this verification document. The complete test inventory contained 192 package entries. There was no Git HEAD. The evidence supports a supervised public-document experiment. The remaining date and supersession errors can change which obligations a reader sees.

**Trigger and cause.** In a disposable HTTP review, upload an original with an ordinal date and a change effective at the last signature. Put deletion and replacement in one paragraph, qualify the replacement with a separate exception, append text, then renumber a section. Compare March 15 and 16, 2024. Ask about the return deadline and exceptions. The original reader missed both dates and modeled one unresolved instruction. Its segmentation joined the exception to an unrelated edit. Month names also collided with a modal verb. Unqualified date matching, a single target per block, missing renumbering links, single-passage selection and unconditional promotion of partial-edit headers caused errors. The first-ten API records separately demonstrate headings, abstentions and absent supporting paths.

**Changed paths.** `clausetrace/contract_dates.py` separates opening dates, last-signature evidence and explicit change dates. `clausetrace/agreements.py` splits instructions, preserves source numbering and handles simultaneous moves, corrections, deletion, partial edits and explicit supplements. `clausetrace/contract_graph.py` stores and checks qualification, renumbering and supplement links through SelfGraph and HydraDB. `clausetrace/contract_evidence.py` and `clausetrace/contract_reader.py` rank the requested fact, allow a focused model check, expose initial selection, follow earlier changes and attach up to three supporting quotes. `clausetrace/workspace/agreements.js` shows the paths, date text and moved numbers. See `docs/AGREEMENTS.md` and `tests/test_agreements_evolution.py`. No party or exhibit dispatch was added. The deployed site and official evaluation were untouched.

**Replay and pictures.** The same probe now resolves both dates, applies all four operations only on the effective date and presents C10 with exception C11. Compare the real isolated client output in ignored `.local/ndav2/proof/parsing-before.png` and `.local/ndav2/proof/parsing-after.png`. The same four examples from the original set appear in `.local/ndav2/proof/reader-before.png` and `.local/ndav2/proof/reader-after.png`. The last example regressed from abstention to an old term. This remains a failure. The local trigger is `.local/ndav2/probe.py`. Browser captures are `.local/ndav2/reader-1320.png` and `.local/ndav2/reader-390.png`.

**Evidence.** The initial replay plan matched the prior ten byte for byte. The new collection was selected and labeled independently before the implementer saw it. The application was frozen before either run. The second set comprised 29 instruments from 22 SEC exhibits. Every source hash and all 59 new phrase anchors were checked before use. The maximum overlap against 607 benchmark documents and 38 other prior texts was 16.17% of the smaller set of 12-word shingles. Template overlap within a chain can be much higher. Prior model exposure is unknown. The two runs used 56 text instruments, 40 questions, 100 successful HTTP operations and 20 closed reviews. All 6,171 source slices matched exactly across the upload, day-before and day-of snapshots. No retries, date overrides, answer substitutions or case exclusions after submission. The reader was local Qwen3 1.7B with no billed inference API. The separate focused check never replaced an initial choice in either run.

| Diagnostic | Earlier ten | Same ten | Unseen ten |
|---|---:|---:|---:|
| Automatic amendment date matches | 4/17 | 15/17 | 14/19 |
| Complete lead, amendment question | 4/10 | 6/10 | 8/10 |
| Complete lead, unchanged clause | 4/10 | 8/10 | 6/10 |
| Complete lead across both | 8/20 | 14/20 | 14/20 |
| Lead and visible support | — | 17/20 | 17/20 |
| Retrieved evidence | 19/20 | 18/20 | 19/20 |
| Strict timeline and full amendment lead | 0/10 | 2/10 | 0/10 |
| Mean seconds per question | 2.10 | 2.78 | 2.38 |
| Median upload plus first question in seconds | 5.44 | 5.67 | 7.90 |

The strict check compares manually against every preregistered edit, its timing and prior scope, plus the locked amendment lead test. An appropriate manual warning still requires review. Five of the eight unseen amendment leads with all anchors were themselves marked for review. In the TESARO example, the application retired all of §2 even though the new term cross-referenced exceptions and the change also specified only the first paragraph. Other gaps include letter amendments, quoted substitution chains, first-paragraph boundaries, signature dates, unrelated boilerplate and older partial edits. Quote matches are evidence coverage. They cannot establish legal correctness.

**Checks.** `make test` passed 295 tests. `make check-agreements PORT=8047` passed 57 checks and desktop and mobile browser interaction. A focused browser check confirmed the two displayed sources, section move and no horizontal overflow down to 320 pixels. `make agreement-replay PORT=8047` verified five prior development sets and isolated teardown. Four of five question leads and all five retrieved sets passed. `make audit` matched the sealed comparison. No benchmark rerun or production review was performed. Source text, snapshots and screenshots for these public examples are retained in ignored lab directories. The report and integrity archive are `.local/ndav2/ClauseTrace-review.html` and `.local/ndav2/ClauseTrace-evidence.zip`. The archive includes the frozen source, manifests, checks, response IDs, scoring scripts and ledger hashes. It excludes full SEC bodies. See its README for local source paths and repeat instructions.

## 15 December 2026. Source-backed clause histories and partial amendments

### Trigger and repair

The local HTTP probe in `.local/ndav3/probe.py` submits a synthetic agreement and two amendments. It checks three dates and two ordinary questions without editing model responses. Originally, a paragraph replacement also retired a separate public-records exception. Two successive return-period edits left ten, twenty and forty days visible at once. There was no per-clause representation of the surviving parts of a passage.

The repaired path keeps the provision as ordered character ranges of immutable source passages. It connects the previous version to the next, records when the earlier wording stops applying, and reconstructs what was effective on a chosen date. The reader filters retired ranges and the review screen can open the underlying sources. The same probe returned ten, twenty and forty days at their respective dates while retaining the exception, legal-hold permission and eight-year duty. The local API evidence is in `.local/ndav3/proof/before.png` and `.local/ndav3/proof/after.png`. The corresponding logs and the reader checks at 1320, 390 and 320 pixels are available beside them.

The first run on new filings exposed a second failure. A compound heading could count as the first sentence, a standalone heading as the first paragraph, and a wrapped preamble as one paragraph only. A reference to an earlier instrument could consume the new instrument's own effective date. A relative extension with no reliable matching wording could leave two conflicting values attached. The follow-up used the six synthetic triggers in `.local/ndav3/follow/regress.py`. The revised parser distinguishes headings from operative units, carries forward surviving introduction fragments to a defined boundary, and checks for the new date predicate after a dated reference. It withholds uncertain relative edits and unbounded preamble replacements for review. The replay images are `.local/ndav3/follow/proof/before.png` and `.local/ndav3/follow/proof/after.png`. A warning alone earns no credit.

Changes include `clausetrace/agreements.py`, `clause_versions.py`, `contract_dates.py`, `contract_graph.py`, `contract_reader.py`, `contract_evidence.py` and `workspace/agreements.js` under the same package, plus `tests/test_agreements_versions.py`, `scripts/verify_agreements.py`, `scripts/run_agreement_set.py`, `scripts/compare_agreement_readers.py`, `Makefile` and `docs/AGREEMENTS.md`. SelfGraph emits version, instruction and source links. The reader uses the relationship snapshot read from HydraDB to traverse successors and suppress inactive text. Date overrides that change the ordering are projected separately.

### Sealed comparison

The initial build fingerprint was `9d37f81069c1a3d42ac180a16d2e5a7142a058c303ed7e3d3e72b35e6ea8ae31`. The original two groups reused identical inputs, questions, date expectations and checklists. The third group was independently selected and labeled before its first upload. Its plan hash was `69b9c631ed086c4076f7324dab29d812d5ccfa1fd4f7858583bd3b0c24d191fd`. All 23 additional instruments were checked against 607 benchmark documents and 67 earlier documents using twelve-word overlap. No prior overlap reached the 50% inspection threshold. The sample contains related templates. No replacements, retries or date overrides were used.

A complete history requires the right original, dates and scope for every required change, including retained exceptions, without unrelated or missing edits. Strict also requires an amendment answer whose primary quote in the expected file contains every locked phrase. Each file group had an amendment question and an unchanged-clause control. I assessed histories against the source checklists. These judgments have no independent legal adjudication. The phrase checks were deterministic.

| Measure | Earlier 20 | Same 20 | First attempt on 10 new |
| --- | ---: | ---: | ---: |
| Complete histories | 3/20 | 7/20 | 1/10 |
| Strict histories | 2/20 | 6/20 | 0/10 |
| Graph primary quote | 28/40 | 30/40 | 7/20 |
| Vector primary quote | — | 27/40 | 6/20 |
| Graph primary and explicit support | 34/40 | 36/40 | 12/20 |
| Graph retrieved | 37/40 | 37/40 | 14/20 |
| Vector retrieved | — | 37/40 | 14/20 |
| Automatic amendment dates | 29/36 | 33/36 | 6/13 |
| Graph mean seconds per question | 2.58 | 3.36 | 2.75 |
| Vector mean seconds per question | — | 1.99 | 1.98 |

Both arms use identical extracted source passages, BGE embeddings, Qwen3 1.7B, eight retrieved passages, the same shortlist logic, up to five model options and the same abstention procedure. The graph arm also uses lexical ranking and temporal projection, so the difference cannot be attributed solely to the database. The pooled first comparison gave graph 37/60 and vector 33/60, with 51/60 retrieved by each. On unseen amendments, both arms selected the full primary quote on just 2/10. On the ten new controls they scored 5/10 and 4/10 respectively. A paired agreement bootstrap interval for the new lead gap includes zero. An after-the-fact feasibility check found a maximum of 32/40 and 9/20 single-passage matches under this segmentation. The denominator never changed.

Graph timing starts at the loopback HTTP call. Vector timing is inside a fresh process for each group and excludes process launch. Cold model work can occur during graph import or the first question. The initial pooled means were 3.15 s and 1.99 s, or 4.60 s and 3.87 s including setup divided over both questions. Both used local models with $0 metered API spend. Power and equipment costs were not measured. Only public and synthetic inputs were used. Ending sessions and observing empty temporary state is not proof of physical erasure.

The initial audit verified 79 instruments including 49 amendments, 188 calls, 128 snapshots, 302 version links at upload and 630 source fragments across snapshots. All 30 sessions ended with no failed requests. The original build passed 320 tests, 82 agreement tests plus browser checks, five development replays with all five primary quotes and isolation checks. The standalone report exercises all 30 rows and 60 questions at three viewport widths. The earlier official ContractNLI result remains separate and unchanged at graph 52.03% versus dense 52.42% answer accuracy and 82.49% versus 74.49% complete evidence. The official inference was not repeated for this product experiment.

### Subsequent regression run on all 30

With the original first attempts preserved, the revised build `2d1ea36d033168968e0047ddbe98e157ef14bc3906b75458c7aca68472db6ec7` ran the same 30 groups again in an isolated local service. The previously measured dense control was reused after checking the source files, plan, ordered passage hashes and saved vector hashes. The graph rerun made 188 successful calls and checked 128 dated states with 297 version links at upload. A stricter review of an unresolved extension lost one primary match on the original set.

| Regression measure | Original 20 | Additional 10, now known | All 30 |
| --- | ---: | ---: | ---: |
| Complete histories | 7/20 | 4/10 | 11/30 |
| Strict histories | 6/20 | 0/10 | 6/30 |
| Graph primary quote | 29/40 | 7/20 | 36/60 |
| Dense primary quote | 27/40 | 6/20 | 33/60 |
| Graph with explicit support | 35/40 | 14/20 | 49/60 |
| Retrieved by either arm, scored separately | 37/40 | 14/20 | 51/60 |
| Mean graph seconds per question | 3.49 | 4.03 | 3.67 |
| Mean dense seconds per question | 1.99 | 1.98 | 1.99 |

The five-point gap has a paired bootstrap interval of −1.67 to +11.67 percentage points. On the Five Prime and Amgen example, the second preamble sentence was replaced twice. The amended §8 term now replaces the old duration and retains the separate exit and survival rules. Two other histories passed once the original and amendment dates in a single sentence were distinguished. None of these improvements changes the blind scores. All four structurally complete cases in this additional set require multiple passages for the amendment question under the frozen anchors.

One regression appeared in a filing where the first clause number was printed after the transition into operative terms. With `.local/ndav3/follow/boundary.py`, the preamble replacement incorrectly superseded the first obligation. The parser now stops before the transition. See `.local/ndav3/follow/proof/boundary-before.png` and `boundary-after.png`. Recomputing both projections on the same 30 groups and 128 dates changed just one group. A fresh SelfGraph and HydraDB replay of that group retained the obligation, with identical primary choices, support and retrieval paths. It still fails on two other edits. The table retains the full replay times. The same initial synthetic API probe matched the repaired log byte for byte.

**Review verdict** for the isolated final source fingerprint `9144da45d307a8c19fcdaf88249f404748e9fa6ca83cc4968a60772bd720e8d7`, excluding this verification log. **APPROVE** for a supervised local experiment. **REQUEST CHANGES** for autonomous use. The final snapshot passed 336 tests, the five development structure replays and desktop and phone interaction checks. The full 30-matter replay preceded the last boundary correction. There was no new unseen batch after the correction. Unnumbered letters, conflicting or unsupported dates, stale definition fragments, instruction boundaries and incomplete multi-passage answers remain material gaps. Style diagnostics are separate from the tests. A broad Ruff run reported repository style findings, including regular expression aliases. The focused syntax and undefined-name checks passed.

Use `make eval-agreements` as documented in `docs/AGREEMENTS.md`. The ignored evidence directory `.local/ndav3/` contains the local plans and ledgers, `ClauseTrace-history.html`, `ClauseTrace-history-evidence.zip` and the portable `recompute.py`. The ZIP contains hashes, source URLs, the source snapshots and the manual findings. Full public source texts and raw date and upload responses stay in the local evaluation directories. Fresh model runs require the exact input texts, models and local dependencies. The independent official benchmark seal is checked with `make audit`.

## 15 December 2026. Change impact for uploaded agreements

**APPROVE** for supervised local trials with public or redacted material. **REQUEST CHANGES** for unattended permission decisions or confidential production uploads. The 13 implementation, packaging and test files in `.local/impact-lab/fingerprint.json` have a combined SHA-256 of `7dd776829261fc2fc673aa8b3a5cc416cfd17b501feb16e0982c2dcc3f8f9d00`. The digest covers the sorted JSON map of file names to SHA-256 values. The documentation and local evidence are outside this digest.

### Observed failures and replays

Each pair below shows the same input and action in a disposable local review. The images live under `.local/impact-lab/demo/`.

* `before.png` and `after.png` show the auditor request. Moving from 31 May to 1 June used to clear a one-time answer. The request had no stored dependency list. Now it stays in the session and links the original disclosure provision to the amendment requiring prior written consent. The separate definition test changes who qualifies as a specialist and leaves an unrelated tax request alone.
* `partial-before.png` and `partial-after.png` show a request relying on §3 while §1 replaces one word. Consulting the whole reconstructed section incorrectly counted a retained word as new evidence. The topical check for an unlinked partial edit now uses the edit instruction. A directly linked partial change still warrants inspection.
* `format-before.png` and `format-after.png` show the H&E and United Rentals filing with a reviewer-selected reserved provision. The searchable PDF wrapped the subject of an instruction across two lines. The parser treated the verb as the start of another instruction. Keeping the original span across this wrap links §8 to its replacement. Both PDF and Word file orders passed after repair. These files were re-rendered from the public export. The mixed-format test covers a single matter.

The register, source validation and comparisons live in `clausetrace/contract_impact.py`. The verified graph, isolated worker, API and line handling changed in `clausetrace/contract_graph.py`, `clausetrace/contract_worker.py`, `clausetrace/local_review.py` and `clausetrace/agreements.py`. The local interface uses `clausetrace/workspace/agreements.html`, `agreements.js`, `agreements.impact.js` and `agreements.impact.css`. The Makefile runs `tests/test_contract_impact.py` and `tests/impact.cjs` with the agreement checks. The source allowlist in `scripts/package.py` includes the browser test. No official benchmark inputs, predictions or release archives were updated.

### Public replays

We checked hashes before sending 15 originals and 22 amendments as text to the local API. We tracked 41 hypothetical requests across 15 matters. For the first five matters, we ran each request first with suggested evidence and again with known sources. Each matter used one review date at or after the amendment. The 21 questions include 11 changed cases, nine unchanged controls and a separate question about retained wording in a changed provision. Both modes flagged that last case. An alert can mean a date or dependency needs confirmation. It does not establish which wording changed.

| Evidence selection | Alert on changed case | Expected prior passage flagged | Alerts on controls |
|---|---:|---:|---:|
| Suggested | 11/11 | 8/11 | 3/9 |
| Reviewer-selected | 11/11 | 11/11 | 2/9 |

The automatic misses were LB-01, ER-01 and VG-01. The reviewer knew the grounds in advance. In the other ten matters we reused existing amendment and control questions as request reasons. All ten amendment questions received an alert, six linked to the expected amendment file and seven control questions also received an alert. This second check measures a document link only. These are development replays after inspection and refinement. The results do not measure unseen accuracy, the legal correctness of an answer or a comparison with another retrieval system.

Excluding the amendments removed all linked changes across 15 matters and restoring them reproduced the same results. After the mixed-format repair, extraction and instructions matched the pre-repair parser on all 35 available public text sets (89 files), including the 15 above. The additional 20 sets were parser comparisons only. The end-to-end public text replays preceded this final line-wrap repair.

### Verification and limits

The project suite passed 353 tests and the focused Ruff error checks passed. The agreement target with prepared dependencies passed 115 tests and both Chrome checks, including the new flow at 320, 390, 768, 1024 and 1440 pixels. A separate API check rejected changed sources, duplicates, invalid requests and an attempt to exclude the original. Two successive additions and rollback kept existing requests. Ending one of two active reviews rejected the late answer and subsequent access with HTTP 401. The other review continued with HTTP 200. The lab's disposable graph handles and token were removed after shutdown. This checks application behavior only. It gives no physical erasure guarantee.

Follow [the local guide](AGREEMENTS.md#track-the-impact-on-a-request) and run `make check-agreements PORT=8047` against a fresh local instance. For the focused browser replay run `CT_SITE=http://127.0.0.1:8047/ node tests/impact.cjs`. The local report and archive are `.local/impact-lab/ClauseTrace-impact.html` and `.local/impact-lab/ClauseTrace-impact-evidence.zip`. No raw documents are included. Unknown dates, unclear targets, incomplete passage selection, OCR and clauses that keep some wording can all require manual comparison. A lack of detected changes cannot establish permission.

## 15 December 2026. ContractNLI evidence reader

### Failure and trigger

Replay the original sealed 1.7B comparison on 61 development agreements using the same 17 statements on every document. The original reader chose a label before choosing a citation. It missed 94 of 95 contradictions in the graph arm. Although the graph retrieved every annotated source on 79.15% of checks with evidence, it answered only 529/1,037 correctly. Dense answered 532 correctly. A separate 4B development study also left many errors with all evidence present. The original [official comparison](../benchmark/official/README.md) remains a negative result.

### Implementation under review

The original protocol is intact. The new lock is `fab39d86b34b9278344833b1005e43745d64c43e015be932d782e591ee28f919`. Training on the pinned 423 documents produced checkpoint `8c2d4ca703a325d7c19b50a5514cb77b6cd9165bb6f99d96b56aea4ee3de81a7`. The fit, reader, graph selection and registered runner live in `benchmark/evidence/` and `clausetrace/scope_*.py`. All retrieval methods share one frozen Qwen3 1.7B and the same evidence classifier. Supervision on the public training split teaches the two heads to rank likely evidence and decide between entailment, contradiction and a null outcome. The graph retrieves additional passages through verified SelfGraph and HydraDB links. Edges are selection hints only.

`Makefile`, `scripts/evidence_report.py`, `scripts/package.py`, `scripts/scorecard.py` and `scripts/inspector.html` support reproduction, replay, staging and inspection. `clausetrace/checklist.py` and `scripts/nda_checklist.py` apply the registered model to a dated, temporary review snapshot. The default web free-text reader is unchanged. No changes to the original benchmark were necessary.

### Evidence

- The after replay used the same development documents, statements and 800-token cap. Graph scored 857/1,037, vector 828 and reranked hybrid 854. Graph detected 58/95 contradictions. Development runs use different readers across revisions. Compare retrieval methods within the same revision.
- Before and after images of the actual sealed development replays are in ignored local paths `.local/lift/proof/before.png` and `.local/lift/proof/after.png`. Companion terminal output is in the two same-named log files. The development seals begin `1a2174d11bbaa4c3` and `a86224c27f188e2e`. The images remain outside the source archive.
- `make evidence-dev` ran before `make eval` with the same fitted checkpoint and plan. The runs are `20261214T221034Z-6c0bbf6337f9` and `20261214T221859Z-4c1908d5750c`. The [official ledger](../benchmark/evidence/observed/test/questions.csv) has 6,273 rows. Graph scored 1,759/2,091 versus 1,688 vector and 1,753 hybrid. The graph won 92 and lost 21 vector comparisons. Only eight labels differed with the links disabled. Seven improved and one regressed.
- An independent count from the raw prediction file and scoring key recalculated every correct total, evidence count, mean latency, citation overlap and agreement-level paired interval. A separate replay reconstructed the scored and reference ledgers from the source downloads. A copied export missing one record was rejected even after rehashing. The separate exporter revision corrected pluralization and added a CSV cross-check of graph usage. The inference, scoring lock and raw measurements were unchanged.
- Of 1,188 questions with evidence, graph retrieved all marked passages on 1,126, and answered correctly with a matching citation on 945. It missed 89 of 220 contradictions. The [published report](../benchmark/evidence/observed/test/README.md) separates setup and question latency. The local API meter excludes hardware and energy.
- The existing web review passed all five public bundle replays on isolated port 8196. A second concurrent review stayed available after the first ended during inference. The new checklist completed 17 checks each on LogicBio–Alexion and the dated-letter bundle. All 31 cited passages mapped back to the supplied text. Three other bundles required manual review of date or amendment warnings. The checklist test covers traceability only. It provides no accuracy estimate for new amendments.
- The original submission and this follow-up use the same public test split. Prior aggregate results were known. The trained head targets the fixed ContractNLI hypotheses. The pipeline has no independent guarantee for new statements or legal decisions. The local graph is disposable by design. No secure erasure or confidential-upload certification is claimed.

### Review verdict

**APPROVE** for the registered comparison and local screening implementation at code fingerprint `f422f4031bec0c000132396850ffed2f6010ff10e7710e8c16f12775c4bd0a03`. The fingerprint hashes the canonical path-to-SHA256 map of 24 code, lock, plan and test files. The local inventory is `.local/lift/proof/implementation.sha256`. The second report replay reproduced the question CSVs, summaries and prediction seals byte for byte on both splits. The checkout and extracted source package passed all 375 tests, both protocol locks and the paired report verifier. The archive was checked with the installed runtime. No second full training experiment was used for selection.

The benchmark page and all eight local inspector filters were exercised at widths 1440, 390 and 320. The dashboard flow passed six widths. Scorecard screenshots are in `.local/lift/proof/result-1440.png` and `.local/lift/proof/result-390.png`. The desktop and phone upload tests, impact scenarios, source checks and local service isolation passed. This verdict covers local verification. No publication, external deployment, or change to the free-form web reader is implied.

## 15 December 2026 · Free-form questions on uploaded NDAs

### Reproduction and corrections

The disposable service used a separate runtime, loopback port 8198, graph port 17705 and a temporary workspace per upload. Only synthetic and public inputs were submitted. The initial browser trigger was an NDA requiring destruction within thirty days of a written request. A separate amendment changed only the duration to seven business days. The old question path displayed a gap and an instruction. It required the reviewer to combine the two. The new response shows the duration and the assembled sentence, with three offset-checked fragments across two files.

The same question, a date before the change, a question with no fee evidence, and the addition of an amendment after asking were exercised through the browser. The worker replaces the session reader when files are appended. This prevents stale feature reuse. An explicit “as of” date updates the view and the evidence snapshot together.

The first integration sometimes selected a different obligation with the same units. It also missed an equivalent grant to receive information. The reader independently checks stronger subject matches and can reverse the perspective on a named recipient. Splitting a long sentence during retrieval had separated a prohibition from its exception. Display now restores the source sentence, checks each range again and warns about long matches. On the five familiar public examples the returned wording contained the expected anchor in three cases before these corrections and five afterwards. This is a development check.

A second synthetic trigger changed an oral confirmation deadline without a numbered target. The first version showed the earlier twenty days despite a general warning. A relevant unresolved instruction now blocks the live answer and is separately displayed for manual comparison. Future and excluded changes are skipped. The same probe showed a missing access exception in a compound question and an abstention on an explicit denial. The correction checks nearby wording for uncovered question terms, separates temporal conditions from direct timing questions, and recognizes a denial that matches the full requested action. A question about an unsupported benefit remained unanswered. The earlier effective date still returned twenty days. The browser test also appends an unresolved second amendment and verifies that the response carries no direct citation or selected answer.

The app changes are in `clausetrace/web_reader.py`, `clausetrace/contract_worker.py`, `clausetrace/workspace/agreements.js` and `agreements.css`. Startup, packaging and verification changes are in `Makefile`, `scripts/package.py`, `scripts/verify_web_reader.py`, `tests/test_web_reader.py` and `tests/upload-reader.cjs`. The model and official comparison remain frozen. The personal upload path stays on loopback.

The ignored local evidence directory is `.local/web-reader/proof/`. The PNG files are the browser views or browser captures of actual local API console output. They supplement the raw logs, JSON, code fingerprints and tests.

| Trigger | Before | After |
|---|---|---|
| Same browser deadline question | before.png | after.png, after-390.png, after-320.png |
| Same six synthetic questions | queries-before.png | queries-after.png |
| Five public examples | public-before.png | public-after.png |
| Long hiring provision in that replay | split-before.png | public-after.png |
| Unresolved amendment, two-part question and exact prohibition | extra-before.png | extra-after.png |

First attempts and replays use the separate `blind` and `replay` directories in `.local/web-reader/`. Each has a lock and a response seal. The selection and source provenance are in `.local/blind-four/`. The earlier code changes are recoverable from the `frozen` overlay against the shipping source. See [the results and limitations](WEB-READER.md).

An intermediate guard blocked too many answers. The synthetic request for a report deadline was refused because an amendment about access to a vault also mentioned a written request. The same trigger now shows the original deadline provisionally, with weak matches separate. A question about access to the vault still goes to manual review. The images are `.local/web-reader/proof/overlap-before.png` and `.local/web-reader/proof/overlap-after.png`. The relevant helper is `blocks_answer` in the upload reader. No time limit, recipient, party, source file, question ID or gold answer from any of the ten matters is used as an application rule.

The final run is stored under `.local/web-reader/final/`. The earlier `replay/` is the intermediate guard experiment. The original and intermediate code overlays are `frozen/` and `pass2/` under the same parent. The intermediate response seal is `1f2d3638d7066157bbe39fa35fa0f2bcf68bfa3728bbc3fae568b3a444e8e318`. Each overlay matched its lock against a fresh unpacked archive. The app did not read either evaluation directory. Only the separate collector and the reviewer used those directories.

The original development suite, the command-line replay of five known bundles, desktop/mobile review, two tracked file requests, exclusion, restoration and cancellation were exercised. In the lifetime probe, ending the first review during inference returned 200, its interrupted answer and subsequent access returned 401 and the second review stayed available with 200. All five known examples returned the expected leading source in the integration replay. These familiar cases are excluded from the unseen score.

The already-running loopback preview on 8047 accepted an original and amendment together, but its old API handler rejected the second upload during an open review. The fresh isolated service passed this operation. The stale preview was confirmed idle with no active worker or connected client, then restarted using its original local launcher. The same request now reports two files and one applied change. See `.local/web-reader/proof/append-before.png` and `append-after.png`. The full browser workflow then passed on port 8047, including the historical answer, abstention, disputed edit and cleanup. The same deadline probe returned HTTP 200, method evidence-v2 and seven business days. See `live8047final.png`, `live8047final-390.png` and `live8047final-320.png` in that directory.

### Review verdict for the upload integration

**APPROVE** for local, supervised public-document review on application and harness fingerprint `908250b708fa938b151e02b17afe4b21418eb19b7d4c5ab052c8bfd881a2fb9e`. **REQUEST CHANGES** for unattended decisions or confidential use. The final replay had 13 complete answers, six partial, one wrong subsection without a warning, and ten requests for manual review. The score for complete answers stayed 13/30. This is a small custom evaluation. It is separate from the registered official results. In particular, the 84.12% ContractNLI result cannot be applied to these uploads.

The final project suite had 390 passing tests. Both protocol hashes and the archived evidence report pair verified. The specific reader test file also passed all 15 tests in an unpacked source-only distribution. The offline results page was inspected at desktop and mobile widths. Its filters, 30 entries and 60 response links were verified. The study lacks signed PDF, scan and private-document coverage. Physical erasure, automatic legal decisions, external deployment and publication were outside this verification.

## Agreement walkthrough

The review opens a real [LogicBio and Alexion SEC exhibit](https://www.sec.gov/Archives/edgar/data/899866/000110465922109684/tm2228330d3_ex99-d4.htm). Its two text exports must match the SHA-256 values in [the public fixture manifest](../tests/fixtures/nda_examples.json). This previously inspected example illustrates the workflow. It does not contribute to either accuracy study.

With the document service running on port 8047, install Chrome, Playwright for Node and FFmpeg with libx264. Prepare the exact exports described in [the agreement guide](AGREEMENTS.md) under `.local/nda-examples/logicbio-alexion`. A different directory can be supplied through `CT_PUBLIC_PAIR`. A mismatched export stops capture.

```sh
make scorecard
make check-agreements PORT=8047
node media/walkthrough.cjs --rehearse
node media/walkthrough.cjs
```

The rehearsal exercises the actual file inputs and HTTP requests with shortened pauses and writes inspection frames. The full run records the Chrome content area at 1920 × 1080, 30 frames per second, using the live browser clock. A pointer follows mouse events because headless Chrome omits the system pointer. Browser chrome, native file dialogs, microphone and camera are outside the capture. Playwright supplies the two verified files through the file chooser events. Neither the answer service nor the results page is intercepted.

The recorder opens the architecture view and returns to file selection during the first minute. It verifies five answers against their source files and sections. Those checks cover the survival period in section 4.2 on consecutive dates, the end of the term in section 4.1, the routine backup exception in section 3.6 and the forum in section 6.4. The recorder also opens the replacement instruction through the source path, checks review closure and verifies that the results page only covers ContractNLI. The MP4 is finalized only after those checks pass. The accompanying JSON contains elapsed times and action names. Use a fresh `CT_FOOTAGE` directory to keep another take. The default is `output/video`.

The benchmark page reads the verified ContractNLI reports. Free-form questions are outside its scope. See the [separate upload report](WEB-READER.md) for the limitations of that workflow. Changing the interface does not rerun the frozen benchmark. See [the evaluation protocol](../benchmark/evidence/README.md) for reproduction.
