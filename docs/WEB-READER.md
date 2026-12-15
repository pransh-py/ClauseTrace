# Asking about an uploaded NDA

Run `make local PORT=8047` on Apple Silicon with Docker, then open [the review](http://127.0.0.1:8047/agreements). The first setup may fetch public model weights and the pinned training split. Once the weights exist, the startup check verifies the existing checkpoint. Use public or redacted copies. This loopback service does not enable customer uploads on the public demo.

Upload the original and the amendments as separate files. PDF, DOCX and UTF-8 TXT share the [same limits and date checks](AGREEMENTS.md). Select **Find an answer** and ask one question in ordinary English. A changed date persists until you change it again. Select the original date or today's date explicitly when switching back.

## What happens when the deadline changes

Suppose section 2 says a recipient must destroy copies within thirty days after a written request. A later amendment changes only the duration to seven business days.

1. Ask “How much time do we have to destroy copies after a written request?” The reader can show **seven business days** and the complete sentence. Expand the original and amendment filenames to see the two retained parts and the new words between them.
2. Ask “As of 2025-03-11, how long did we have to destroy copies?” In the example the amendment took effect on 1 May 2025, so this reading shows **thirty days**. The review date and the changes panel update together.
3. Try a question the documents do not answer, such as the fee for a consultant. A declined answer has no direct citations. Check the original before inferring that a duty is absent. A warning alongside an answer means some wording or its scope needs review.
4. **Add amendment** rebuilds the reviewed graph and clears the old answer. Ask again. **End review** revokes access to the workspace. There is no guarantee of physical erasure.

## How the web reader works

- Each workspace runs its own worker. SelfGraph extracts source relationships and stores them in its temporary HydraDB graph. The graph reader checks the stored edges, projects the selected effective date, and reports conflicts. Earlier, future and excluded clauses remain available for inspection.
- The worker reassembles active source ranges for partial edits, then independently checks fragment offsets. With disputed changes it can show provisional excerpts. An unresolved edit cannot silently supply replacement text. Confirm uncertain dates before relying on a response.
- Clause retrieval and a BGE plus BM25 sentence index propose evidence. Live references and qualifications connect candidate passages. The two verified evidence heads over local Qwen3 1.7B features rerank them. The reader uses combined evidence support because a question has no true or false label. The 800-token retrieval budget covers the selected candidates. A long sentence can be restored for display after selection.
- Qwen chooses a passage or declines. The reader can recheck a closer subject on its own. A shortened answer must be an exact, unique substring in the cited wording. Otherwise the reader shows source text. The browser exposes the file, section, normalized character offsets, path and linked changes. Valid offsets alone do not establish that the passage actually answers the question.
- The same tab can check statements and track file requests using their existing paths. No answer grants access or executes an action. See [handling, expiry and storage limits](AGREEMENTS.md#processing-and-boundaries).

## First-attempt protocol

These ten public matters test the upload workflow. They are separate from the official ContractNLI test split and are too small to establish a general accuracy rate. The comparison with vector RAG remains in the [registered benchmark](../benchmark/evidence/README.md).

One independent worker located new SEC exhibits and wrote three questions per matter with separate expected answers and exact quotations. The cases include multi-amendment chains, redactions and questions about an earlier date. The source exports preserve the extracted body text. The test does not cover image-only signatures, maps, private data or OCR reliability. The source files were screened against the previous local collections. Pretraining exposure is unknown.

The collector fixes the application, harness, model, plan and gold hashes before sending the files. It sends only filenames, file contents, questions and review dates through the loopback application. It never submits the source manifest's expected instrument dates. An explicit historical review date is supplied with each earlier question. Every matter uses one fresh review, no retries, no corrections. The collector seals all responses before the answer key is read for scoring.

A full answer must state the requested fact, material qualifications and time scope, with its sources verified. A partial gives relevant information while omitting something material. A wrong topic, value or time receives no credit. An abstention or failed request also counts as a miss. Review warnings are recorded independently. The automatic same-file literal anchor count is a diagnostic, since correct paraphrase, incomplete answers and superseded wording can all affect literal matches.

The first version could show outdated original text under a review warning. An intermediate guard then withheld every likely conflict. That intermediate replay produced 10 complete answers, four partial answers, one wrong answer and 15 requests for manual review. It hid correct answers when unrelated changes used similar phrases. In a separate synthetic example, a vault visit and a deadline to supply reports both referred to a written request.

The final check considers the linked target, what the question is asking about and the subject of the potential conflict. A shared trigger alone is insufficient. If a strong unresolved conflict remains, the application declines to present a settled term and shows the source of the disputed edit. Weaker matches remain inspectable with a provisional answer. A review flag does not establish that a change applies. These safeguards are heuristics and can still miss a material amendment or block a valid answer. Both replays are diagnostic, since the first results were already known.

The manual review awarded full credit to 13 of 30 answers in both the first and final runs. The literal same-file check found 30 of 59 expected quotes on the first run and 31 on the final run. Thirteen questions included every expected anchor in each run. For example, the final version recovered the legal archive exception but sent the original subject-matter question in the redacted case for manual review. The overall full-answer count did not improve.

The remaining wrong answer in the final run is significant. In the TradeStation / Monex historical question the user requested the recipients in section 2(b). The app returned section 3(a), which mentions section 2. The quote and path were valid but the answer was wrong and carried no warning. Always check the cited subsection. Multi-part answers and unnumbered amendments also require manual verification. The app is suitable for finding and comparing text on public or redacted material. It is unsuitable for unattended authorization or legal decisions.

## Results on public uploads

### First try

| Questions | Complete | Partial | Wrong | Declined | Review required |
|---|---:|---:|---:|---:|---:|
| Changed term | 2 | 2 | 3 | 3 | 0 |
| Unchanged control | 7 | 2 | 0 | 1 | 0 |
| Earlier date | 4 | 3 | 2 | 1 | 0 |
| Total | 13 | 7 | 5 | 5 | 0 |

All ten workspaces closed. The app returned 4 direct answers without warnings and 21 provisional answers. All 35 cited fragments matched their source text, live offsets and recorded path. Mean upload time was 7.04 s. Mean question latency was 6.35 s, with a median of 3.79 s. First questions averaged 12.05 s and subsequent questions averaged 3.51 s.

Application and harness fingerprint `74e623a843e181a8f50ce5e983011a026db2b3f61fb9e5d67991b711ad433578`

Response seal SHA-256 `74f3fb1dd43ccf08647fd1d86b2a2c8aead1f55e53f04f6a45a383b35fd5518a`

### Replay after safeguards

| Questions | Complete | Partial | Wrong | Declined | Review required |
|---|---:|---:|---:|---:|---:|
| Changed term | 2 | 1 | 0 | 0 | 7 |
| Unchanged control | 8 | 2 | 0 | 0 | 0 |
| Earlier date | 3 | 3 | 1 | 0 | 3 |
| Total | 13 | 6 | 1 | 0 | 10 |

All ten workspaces closed. The app returned 5 direct answers without warnings and 15 provisional answers. All 32 cited fragments matched their source text, live offsets and recorded path. Mean upload time was 4.16 s. Mean question latency was 3.74 s, with a median of 2.20 s. First questions averaged 7.66 s and subsequent questions averaged 1.79 s.

Application and harness fingerprint `908250b708fa938b151e02b17afe4b21418eb19b7d4c5ab052c8bfd881a2fb9e`

Response seal SHA-256 `384fb4791d178b38de84ff5f37e027197667c8498b5431a8103a2eb8e6427574`

These are elapsed HTTP times on one local Mac, excluding upload time from question latency and including model initialization when needed. No metered inference API was called. The $0 API cost excludes hardware, electricity, model downloads and training. Only 20 of the 27 instrument dates matched the independent references automatically. No dates were fixed during either run. The earlier query date is distinct from an instrument's effective date.

## Matter-by-matter review

The three positions in each result are changed, unchanged and earlier. F means full credit, P partial, W wrong, A declined and R unresolved amendment requiring review. A review flag is a withheld answer and earns no credit. These are manually reviewed outcomes. A strict independent check also looks for all expected quote anchors in the correct file. See the local ledgers for question-level evidence.

| Matter and SEC exhibits | First | Replay | First-attempt findings |
|---|---|---|---|
| Move / News Corporation [1](https://www.sec.gov/Archives/edgar/data/1085770/000119312514372671/d804413dex99e4.htm) [2](https://www.sec.gov/Archives/edgar/data/1085770/000119312514372671/d804413dex99e5.htm) | FAF | FFF | Correct percentage and prior rule. Missed the archive exception. |
| Cost Plus / Red Mountain [1](https://www.sec.gov/Archives/edgar/data/798955/000119312507083870/dex2.htm) [2](https://www.sec.gov/Archives/edgar/data/798955/000119312507189827/dex3.htm) [3](https://www.sec.gov/Archives/edgar/data/1374588/000119312507263856/dex4.htm) | AFP | RFP | No ceiling. Correct governing law. The securities list lacked the governing prohibition and consent requirement. |
| webMethods / Software AG [1](https://www.sec.gov/Archives/edgar/data/1035096/000095013307001773/w33466exv99wxeyx6yxay.htm) [2](https://www.sec.gov/Archives/edgar/data/1035096/000095013307001773/w33466exv99wxeyx6yxby.htm) | AFP | RFP | Declined the special disclosure question. Correct election and certification. Omitted the need-to-know requirement. |
| Corvus Gold Nevada / AngloGold Ashanti USA Exploration [1](https://www.sec.gov/Archives/edgar/data/1067428/000095015721000759/ex99-2.htm) [2](https://www.sec.gov/Archives/edgar/data/1067428/000095015721000759/ex99-3.htm) [3](https://www.sec.gov/Archives/edgar/data/1067428/000095015721000759/ex99-4.htm) [4](https://www.sec.gov/Archives/edgar/data/1067428/000095015721000759/ex99-5.htm) | WPP | RPP | Used the original term for the renewal. Omitted the proof condition and the original date anchor. |
| Playboy / Rizvi Traverse [1](https://www.sec.gov/Archives/edgar/data/1072341/000119312511012985/dex99e9.htm) [2](https://www.sec.gov/Archives/edgar/data/1072341/000119312511012985/dex99e10.htm) [3](https://www.sec.gov/Archives/edgar/data/1072341/000119312511012985/dex99e11.htm) | AFA | RFR | Found the continuing restriction. Declined the revised endpoint and the two earlier restrictions. |
| Terns / Merck [1](https://www.sec.gov/Archives/edgar/data/1831363/000119312526144514/d43298dex99d2.htm) [2](https://www.sec.gov/Archives/edgar/data/1831363/000119312526144514/d43298dex99d3.htm) [3](https://www.sec.gov/Archives/edgar/data/1831363/000119312526144514/d43298dex99d4.htm) [4](https://www.sec.gov/Archives/edgar/data/1831363/000119312526144514/d43298dex99d5.htm) | PFF | PFF | Found both anniversary formulas but omitted the amendment date. Correct backup restrictions and original expiry rule. |
| Care.com / IAC [1](https://www.sec.gov/Archives/edgar/data/1412270/000104746920000213/a2240423zex-99_d3.htm) [2](https://www.sec.gov/Archives/edgar/data/1412270/000104746920000213/a2240423zex-99_d3.htm) | WFW | RFR | An affiliate definition was presented for both disclosure questions. Correct independent development exclusion. |
| Greenway / Vista [1](https://www.sec.gov/Archives/edgar/data/1080747/000119312513390944/d606474dex99d2.htm) [2](https://www.sec.gov/Archives/edgar/data/1080747/000119312513390944/d606474dex99d3.htm) | FFF | FFF | Named recipients, secure channel, backup access and earlier consent all matched. |
| TradeStation / Monex [1](https://www.sec.gov/Archives/edgar/data/1111559/000119312511133897/dex99e2.htm) [2](https://www.sec.gov/Archives/edgar/data/1111559/000119312511133897/dex99e3.htm) | PFW | RFW | Found the financing limit but missed responsibility. Correct standard of care. Wrong subsection on the earlier date. |
| RainDance / Lawrence Livermore National Security [1](https://www.sec.gov/Archives/edgar/data/1391950/000095012314009360/filename9.htm) [2](https://www.sec.gov/Archives/edgar/data/1391950/000095012314009360/filename9.htm) [3](https://www.sec.gov/Archives/edgar/data/1391950/000095012314009360/filename9.htm) | WPF | RPR | Returned a general duty for a redacted change. Omitted identification at disclosure. Correct original subjects. |

## Replaying these checks

The local-only study keeps the public texts, the separate answer key and the response bodies out of the source archive. The ten matters came from 24 SEC exhibits. Some exhibits contain multiple documents. The local manifest records exact text hashes, the extraction boundaries, duplicate exclusions and source URLs. A re-export with different formatting may produce a different hash. Questions are fixed in the plan. Each has a type, a free-form question and an optional cutoff.

With the original local study files available, start the loopback app with `make local PORT=8047` and run the following in a separate terminal from the repository root. Each collection needs a new directory. Use this collector on public fixtures only. It saves answers and source fragments to disk. It is separate from interactive workspace handling.

```sh
data=.local/blind-four
out=.local/web-reader/reproduction-$(date +%s)
.runtime/venv/bin/python -m scripts.verify_web_reader collect \
  --plan "$data/plan.json" --gold "$data/gold.json" --port 8047 --output "$out"
.runtime/venv/bin/python -m scripts.verify_web_reader audit \
  --plan "$data/plan.json" --gold "$data/gold.json" --output "$out"
```

To inspect the sealed first attempts, use the audit command with `out=.local/web-reader/blind`. The final replay uses `.local/web-reader/final`. The study's first version can be reconstructed in a separate copy of the same source by overlaying `.local/web-reader/frozen/` and matching the file digests in `blind/lock.json`. Replaying the current code evaluates the current reader. The audit checks hashes and literal evidence, leaving judgment of scope, omissions and timing explicit. The first-attempt question grades and reviewer notes live in `.local/web-reader/results.tsv`.

For a distributable regression test without the separate data, run `make check-agreements PORT=8047` against the running service with Playwright and Chrome available. The browser test uploads synthetic files, adds an edit, asks a question before and after the change, inspects source links, checks an unsupported question and appends an unresolved amendment. The benchmark itself remains runnable with `make eval`.

The public selection fingerprint is `2e8dd13f7b03074c7c2c357161b0a3739f8d873d0b3be041b7140b8f07d97246`. The plan and independent gold hashes are `2a2b2bf6cac33a3a564a487949a1d48da3f4c4756fb45cbafdec8c769dfce00d` and `8449af027e2b79bf7597f8ca64f05fee72efaf47043df7711d77dc31040c4c1b`. Exact text screening does not establish what material the underlying public models saw in pretraining.
