# Review your own agreement locally

Run `make local PORT=8047` on the supported Apple Silicon setup with Docker running. Open [My NDA](http://127.0.0.1:8047/agreements). The separate public demo at `?view=desk` continues to use Calpine. The public gateway does not expose the local review API. The review is for supervised work with public or redacted copies. Customer secrets require a separate deployment and disposal assessment.

## Walkthrough

1. Choose the original NDA. Add each amendment as its own document. A mixed PDF containing multiple signed instruments must be split first. Select only documents for the same agreement. The tool can flag some conflicting dates but cannot authenticate the parties.
2. Choose **Review documents**. Each change shows the amendment wording and the linked earlier passages. A full replacement marks earlier paragraphs superseded. A partial change keeps both visible. An unresolved link never retires the earlier wording.
3. Open **Documents** and check the dates against the originals under **Effective dates**. Enter a correction or confirm a suggested date, then choose **Update dates**. An empty override restores the document reading. A supplied date is an assumption by the reviewer. An amendment can refer to a different date for a specific obligation. The overall effective date alone does not establish every trigger.
4. Open the date beside the agreement name. Set **Review as of** to a day before the change. Update and repeat for the effective day. Future text remains available for inspection. The answer reader excludes future and superseded text from current evidence. Open **Documents** and choose **All passages** to search the original texts, including excluded provisions.
5. Ask a question, check a statement, or enter a recipient, file and reason under **File request**. Follow the links under **Sources** to read the original wording. Choose **All changes** to return to the comparison. A question returns an extract from the documents. The model can miss the answer or select the wrong quote. Check all conditions and exceptions. The access review proposes evidence for counsel and cannot change permissions. Notice references are search aids. No messages are sent.
6. **End review** clears this tab and revokes its temporary workspace. **Change files** ends the previous workspace and keeps the selected files in this tab for a fresh review. Reloading requires selecting the files again.

## Ask about an uploaded agreement

Choose **Question**, type a question in English and select **Ask**. The first question can take longer while the local model loads. Check the review date above the answer. An explicit phrase such as “as of 2025-03-11” changes the whole review, including subsequent questions. Correct or confirm uncertain effective dates before relying on the timeline.

For example, if an amendment replaces “thirty days” with “seven business days”, ask “How much time do we have to destroy copies after a written request?” Expand each filename to see which words came from which document. The character ranges are zero-based and exclude the end position in the normalized extracted text. Open the full passage and compare the amendment to see the earlier wording. Use **Add amendment** and ask again to check a later change.

A warning means the displayed wording needs checking. An answer can miss a condition even with an exact source match. An abstention means the reader could not identify a direct answer. It does not establish the absence of a restriction. See the [reader design, limitations and first-attempt results](WEB-READER.md).

## Track the impact on a request

1. Start with an original agreement or open **Documents** and choose **Preview original only** if the amendments are already loaded. Verify effective dates, then set **Review as of** to the date you want to examine.
2. Select **File request**. Enter the recipient, file and reason. Under **Choose supporting passages**, select the active clauses you actually rely on, including any separate grounds. Leave it empty for suggestions from the local reader, retrieval and the document's references. Suggestions can miss a relevant source or include an unrelated one.
3. Choose **Check and track**. Each request keeps its own saved evidence and review date. Check the sources and add another request as needed. There is room for 24 requests, each with up to eight supporting passages.
4. Under **Documents**, choose **Add amendment** to extend the current review. You can also preview excluding and restoring existing amendments or change the date. **Change files** starts a separate review and discards the requests. Excluding a file is a preview only. Its source remains available until the review ends.
5. Open each flagged request. Follow passage IDs and amendment instructions to the original texts. **Review again** copies the facts to the form so you can track a separate reading with new grounds. **Remove request** drops an entry. End the review to dispose of the workspace. Nothing watches for changes after that.

| Signal | What it establishes |
|---|---|
| Evidence changed | An amendment affected a tracked passage, its section, or linked evidence. Check the complete text, especially when a sentence or exception survives. |
| Check scope | A date, target or other dependency is uncertain, a possible new restriction was found, or there was no usable starting passage. Open any suggested changes. |
| No linked change | No detected change reached the tracked evidence. This cannot establish that a disclosure is safe. |

The graph connects sections, references, definitions, qualifications and versions. The worker traverses those links from each saved source and compares the two sets of applied instructions. Word and phrase overlap can also raise a manual check when new material has no predecessor. Timing and language heuristics can overflag a request or miss a material change. The side-by-side excerpts focus on the first text difference and may be shortened. Use the complete sources to review long provisions. The first 15 linked changes are shown per request.

The workspace does not determine the legal effect of a change, verify external consents or closing events, or grant access. A separate surviving basis is evidence to inspect. It cannot automatically clear a request. Use only public or redacted copies on the local service.

## Processing and boundaries

| Stage | What happens |
|---|---|
| Reader | Up to 12 files, 8 MiB each, 17 MiB total in the browser. Up to 120 pages per PDF, 380,000 extracted characters and 650 passages across a review. UTF-8 TXT, DOCX body paragraphs and text PDFs. On a Mac with the optional Swift helper, Vision reads image-only pages and marks them for checking. Resolve tracked changes and unlock encrypted files first. |
| Evidence | Extracted text stays separate for each file. A passage ID identifies the file index, Unicode character offsets in normalized text and the first PDF page. Always compare OCR and layout-sensitive text with the original. DOCX automatic numbering, headers, embedded objects, footnotes, redactions, tables and columns may not survive extraction. |
| Graph | SelfGraph calls the agreement extractor on a session source. It binds passages to sections, definitions, references, disclosure and notice mentions, amendments and continuations in a separate HydraDB node. Each read compares the stored relationship IDs and endpoints with the inserted snapshot. A missing relation withholds the response. |
| Review | English drafting patterns identify section-level replacements, additions, removals, sentence edits, quoted substitutions, term extensions and some changed definitions. Two overlapping replacements on one date, missing sections, suspect dates and some conditions are flagged. The model can suggest a related original passage for an unnumbered change. This suggestion never establishes what it changes. Other conflicts may go undetected. |
| Questions | BGE and lexical retrieval use the dated graph. The upload reader applies both verified evidence heads, then Qwen3 1.7B selects a passage and can narrow it to a literal phrase. The worker checks each fragment against the active version. Claims and tracked requests use their separate existing paths. |
| Isolation | Each local review uses an opaque key held in the tab, its own short-lived process, and a loopback Docker node with a read-only filesystem, volatile graph/cache mounts, disabled container logging and a random temporary credential. No external inference endpoint is configured. Browser activity is limited to the current origin. Up to four concurrent reviews per server. |
| End | Fifteen minutes idle, two hours absolute. Processing and status polls do not extend a running deadline. A tab close attempts revocation. The server checks expiry on access and reaps inactive reviews. It stops the process, removes the container and credential, checks removal and retries pending cleanup. Startup checks handles of departed servers. |

No physical erasure guarantee. Authentication of a human reviewer, independently supervised teardown on power loss, encrypted swap, system backups, browser extensions, malicious document sandboxing and crash dumps outside the worker have not been verified. Only run the opt-in process on a trusted machine without a proxy or tunnel. The local API accepts JSON file content via a loopback browser or CLI. No original paths or user-controlled server URLs are imported.

## How the timeline and evidence work

The opening date and an explicit retroactive edit date are separate evidence. The review date determines which version applies. A dated letter may have only a suggested date. Check the signature block, especially if there are multiple parties or ambiguous numeric dates. Entering a date confirms the instrument date. A separate express effective date on an edit still governs the displayed timeline.

Renumbering preserves the source section and moves related subsections together. A replacement can then refer to the new number. Simultaneous moves with conflicting destinations require review. An explicit supplement that disclaims supersession can have its own numbered sections. Unnumbered edits, truncated replacements, mixed drafting styles, partial rewrites and references to other agreements still require close comparison. A partial edit presents source evidence side by side without attempting to rewrite the contract.

Ordinary questions return a primary quote and up to three related passages. The supporting trail identifies the relationship to the selected passage. Related wording can come from a qualification edge, a reference or nearby text in the same provision. A focused check can send one candidate back to the same local model after a weak selection or abstention. The API preserves the initial choice. A second model selection is not independent legal verification. Suggested, conflicting and incomplete edits still require a person to check scope.

## Repeat the checks

Keep the server running and use the same port from another shell.

```sh
make check-agreements PORT=8047
.runtime/venv/bin/python -m scripts.review_agreements original.pdf change.docx --port 8047 --as-of 2025-04-30 --ask "Who may receive confidential information?"
make agreement-replay PORT=8047
```

The UI checks need the Playwright package and Chrome. The second browser check tracks two independent requests, changes a definition and verifies that only the dependent request moves. It also checks exclusion, restoration, removal and ending the review. The replay needs the five verified pairs under the ignored `.local/nda-examples` directory. The CLI prints excerpts on your terminal. Use public files. No test calls the sealed evaluation.

[The example manifest](../tests/fixtures/nda_examples.json) records URLs, expected changes, independent caveats and hashes of reader-rendered text. Full filing bodies are excluded from the distribution. For an existing local example, run `.runtime/venv/bin/python scripts/nda_examples.py dice-lilly --verify`. To reconstruct a pair, pass the example ID and `--web-export PATH` with the complete numbered public reader export (the script checks every line), or `--user-agent "Organization contact@example.com"` with your actual SEC contact. Direct requests were rejected with HTTP 403 in this environment. HTML rendering may differ from the saved export. The checker refuses to silently accept a different hash.

| Pair | Source checks |
|---|---|
| [LogicBio / Alexion](https://www.sec.gov/Archives/edgar/data/899866/000110465922109684/tm2228330d3_ex99-d4.htm) | Sections 4 and 6.4 replaced, sections 7 and 8 added. Verify the survival exception alongside the ordinary period. |
| [DICE / Lilly original](https://www.sec.gov/Archives/edgar/data/59478/000119312523180387/d459740dex99d4.htm) and [amendment](https://www.sec.gov/Archives/edgar/data/59478/000119312523180387/d459740dex99d5.htm) | Term and standstill definition modified. The signature date and beginning of the extended period differ. |
| [H&E / United Rentals original](https://www.sec.gov/Archives/edgar/data/1339605/000110465925006713/tm253288d2_ex99-d2.htm) and [amendment](https://www.sec.gov/Archives/edgar/data/1339605/000110465925006713/tm253288d2_ex99-d3.htm) | Reserved section 8 replaced. A questionable recital citation to section 17 must stay separate from operative wording. |
| [Vocus / GTCR original](https://www.sec.gov/Archives/edgar/data/1603878/000119312514149149/d701401dex99d6.htm) and [amendment](https://www.sec.gov/Archives/edgar/data/1603878/000119312514149149/d701401dex99d7.htm) | Sentence-level changes to 3 and 5, replacement of 10, attachment references require review. |
| [Apellis / Biogen original](https://www.sec.gov/Archives/edgar/data/1492422/000119312526153814/d119834dex99d4.htm) and [amendment](https://www.sec.gov/Archives/edgar/data/1492422/000119312526153814/d119834dex99d5.htm) | Check all three quoted substitutions in 12, 13 and 23. The date changes affect the beginning of each period. Earlier exceptions still require review. |

The first two cases informed development. The initial blind runs on H&E and Vocus exposed errors described in [verification](VERIFICATION.md). The fifth pair was first tested after those four passed. It exposed signed letter date and attachment boundary issues. All five are regression cases now. The optional question check searches for one expected phrase in the selected quote and the retrieval list. A hit does not prove the full legal interpretation. The figures are unrelated to official benchmark accuracy.

## Reading a version

When the target is unique, a sentence, paragraph or quoted substitution is applied to the preceding effective wording. Each range of the resulting text has an original passage ID and absolute character offsets. An edit to an earlier version cannot silently reintroduce a retired phrase. Use the timeline to inspect the reconstruction for each date and the source links below it. A highlighted fragment is from the selected instruction or its replacement text. The reconstruction is an aid for comparison. The underlying source excerpts remain authoritative for inspection.

The extractor sends the instruction, continuations, source passages, retained fragments, predecessor and changed passages through SelfGraph. HydraDB returns the relationship snapshot. The reader follows stored successor paths from superseded hits and filters future versions. A manually entered date can require recalculating the order of events. The API distinguishes links recomputed under that date from links stored at import.

Treat ambiguous references, inconsistent drafting, unnumbered provisions, unsupported changes and ambiguous signatures as manual work. An amendment applied by the parser can still include unrelated text or miss an edit. Compound changes and attachments require particular care. The application does not certify an agreement as legally current.

## Paired diagnostics

The separate application experiment uses the same source files and ordinary questions for both arms. The dense control uses cosine-ranked BGE results over exact source passages. It receives no graph, section validity or amendment links. Both arms have the same eight-candidate ceiling, shared question shortlist and local Qwen passage reader with at most five candidates per selection. The graph can expose which fragments remain active and can send a different amount of text to the reader. This compares the two application pipelines. The official single-agreement ContractNLI comparison remains separate.

Run the opt-in service on loopback. Use only public diagnostic inputs. The local case manifest contains a list named cases. Each case supplies a unique ID, ordered sources with file paths, SHA-256 and expected dates, and ordinary amendment and control questions with phrase anchors and a zero-based evidence document index. The experiment keeps original responses including extracted public text in a new local directory. Keep it outside any public release.

    make eval-agreements PLAN=/path/to/plan.json SOURCES=/path/to/public-inputs RUN=.local/new-run PORT=8047

Choose a fresh RUN directory. Compare the paired lead and retrieved phrase checks in paired.json. Source IDs, times and terminal outcomes are retained. The strict history assessment still requires checking every dated operation, scope, retained exception and replacement against the independently written checklist. A lead phrase match alone cannot determine this outcome. Graph latency includes loopback calls and processing, while the vector control is in a fresh local process per case with no HTTP transport. Timing also depends on when the reader loads. The comparison has no hosted API charges.
