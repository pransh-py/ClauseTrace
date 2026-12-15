# HydraDB hackathon research and decision brief

12 December 2026 · Prepared for the [Prove It hackathon](https://luma.com/hlswhrnt), 13–15 December, 9 AM IST to 9 AM IST

## Recommendation

Build a reviewer for confidentiality agreements that answers a narrow question a deal team faces repeatedly. **Which obligation applies, what qualifies it, and what changed since the previous version?** Call it **ClauseTrace** for the demo.

The strongest demonstration is an analyst who has already found a convincing clause. They need the exception elsewhere in the document, the meaning of a defined term, or the amendment that replaced the clause. A useful answer includes a one-sentence conclusion, its conditions, a short path and verbatim source highlights. A reviewer can challenge each step.

The central experiment is whether a graph retrieves enough *additional decisive evidence* to improve the same language model's answers. A partial-evidence problem exists in the development data. The accuracy gain remains unmeasured. No hackathon application, graph index or official answer run was built during this research.

## 1. What each system does

Imagine an agreement says sales staff must keep customer material private, permits disclosure to Representatives on a need-to-know basis, and defines Representatives elsewhere. A question about sharing a document with an outside accountant may contain none of those exact words.

- **Vector RAG** divides the agreement into passages. An embedding model represents each passage and the question as lists of numbers. Similarity ranks passages. The answering model receives the best ones. It can reason across everything it sees. The weak point is a necessary passage that ranks below the cutoff.
- **A knowledge graph** represents things and claims about them. A node can be a clause, person, term, document or version. An edge connects two nodes and describes the relationship. Properties hold values such as a date or source location. A graph query can start from the clause, follow a term to its definition, then find conditions on disclosure. There is no requirement that the definition resemble the original question.
- **SelfGraph** supplies the text ingestion and knowledge-graph layer. It extracts entities and relations, resolves names, associates evidence and supports history. Its lightweight extraction options are useful for a quick start. Interpreting which exception qualifies which duty requires a domain schema, careful extraction and checks. Its built-in retrieval can start with keyword matches and walk the graph. Embedding seeds are optional. [SelfGraph](https://github.com/hydra-db/selfgraph) · [Insertion and source versions](https://github.com/hydra-db/selfgraph/blob/main/docs/inserting.md) · [Retrieval](https://github.com/hydra-db/selfgraph/blob/main/docs/retrieval.md)
- **HydraDB** is the database that stores and traverses the graph. It is written in Rust. In a distributed deployment it keeps durable data in S3-compatible storage through SlateDB. Query processes cache frequently used data and indexers build structures for fast traversal. It supports a subset of openCypher, a language for matching graph patterns. Bolt lets a compatible driver talk to HydraDB, and an HTTP query API is also available. A snapshot gives one query a consistent view while data changes. It cannot decide whether a claim was true on a past legal date simply by reading a database snapshot. [Architecture](https://github.com/hydra-db/hydradb/blob/main/architecture.md) · [Query guide](https://github.com/hydra-db/hydradb/blob/main/USING-HYDRADB.md) · [Cypher compatibility](https://github.com/hydra-db/hydradb/blob/main/cypher-compat.md)
- **Our product** decides which documents belong together, which evidence may affect a question, when to withhold a conclusion, and how to display grounded findings. An answer model receives source text. The path is assembled from edges actually read by the application. An LLM explanation alone is insufficient evidence.

**A useful mental model** is a search box plus a set of explicit links. Search finds a promising page. A graph follows the references an experienced reader would check. A reviewer can still reject a bad link. Standard databases and conventional software can also represent links. The engineering test is how much these particular links help in a fair comparison.

### How history works

Three dates can differ. A document has a publication or signature date, an effective date and a time the system first obtained it. SelfGraph exposes `as_of` for valid time and `known_at` for the graph's recorded history. Ingesting an old PDF today does not mean the database knew about it at the date on the cover. For a historical demo, explicitly label simulated arrival order or filter the documents available at each step. Preserve the real ingest timestamps. [Time filters](https://github.com/hydra-db/selfgraph/blob/main/docs/retrieval.md)

Updated text under the same source identifier needs an explicit replacement policy. The SDK's `replace_source=True` is intended for replacing a source. An amending agreement usually changes only specific paragraphs. Preserve both original documents, identify the affected paragraph and connect its versions with an explicit replacement edge. Keep unaffected terms. A later mention of the same topic does not establish that an earlier provision expired. [Source replacement rules](https://github.com/hydra-db/selfgraph/blob/main/docs/inserting.md)

## 2. Which idea fits 48 hours?

| Idea | What the professional gets | Public evaluation | Main drawback |
|---|---|---|---|
| **NDA exception and amendment review** | A commercial lawyer checks retained copies, allowed recipients, disclosure notices and surviving duties | [ContractNLI](https://stanfordnlp.github.io/contract-nli/) has 123 test NDAs × 17 checks = 2,091 decisions with three classes, plus annotated evidence for supported and contradicted statements | One contract per benchmark item. A separate live example must demonstrate amendments. |
| **Trial claim review** | A clinical research analyst checks a comparison of two trial arms against the correct outcome, unit and observation period | [SemEval NLI4CT](https://github.com/ai-systems/nli4ct) has 500 labeled test claims, including 271 comparisons. The [task paper](https://aclanthology.org/2023.semeval-1.307/) describes entailment and evidence selection. | The input identifies the trials and section. The relevant sections together have a median of 143 whitespace-separated words in the test set. A full-section baseline is formidable. |
| **Financial calculation review** | An equity analyst checks which year, line item and unit support a computed figure | [FinQA](https://github.com/czyssrs/FinQA) has 1,147 records in its [public test file](https://github.com/czyssrs/FinQA/blob/main/dataset/test.json). The private test is different. | Numbers may improve because of a calculator. Give both methods the same arithmetic engine and hide gold programs and precomputed retrieval. |
| **Cross-year filing investigation** | A research analyst follows changes to a risk, segment or supplier across companies and filing years | [FinMultiHopQA](https://huggingface.co/datasets/domyn/FinMultiHopQA/blob/main/README.md) supplies 15,600 test questions, reference answers and evidence from 10-Ks. | A single large test split, open-ended scoring and a noncommercial dataset license. Its supplied reasoning and per-question evidence can leak the solution. Pool and deduplicate raw text independently, with no question-to-chunk links. |

The last option has an excellent graph story. A polished, independently reproducible score is easier to deliver on ContractNLI. If the team is primarily interested in science, NLI4CT is the alternative I would choose. For the industry requirement it is an evidence-checking tool for analysts, with no patient-specific recommendations.

## 3. What I measured before recommending legal

I ran two local dense-retrieval experiments using the [ContractNLI development data mirror](https://huggingface.co/datasets/domallen/ContractNLI) and [BAAI/bge-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5). The dataset comes from [Koreeda and Manning, 2021](https://aclanthology.org/2021.findings-emnlp.164/). The original [project page](https://stanfordnlp.github.io/contract-nli/) specifies the task, the annotated candidate boundaries, the license and terms. I did not tune on the legal test split.

The 61 development NDAs contained 5,102 candidate spans and 1,037 document–statement pairs. The median document was 1,727 words. There were 519 entailments, 95 contradictions and 423 unmentioned statements. Of the 614 pairs with annotated evidence, 341 cited multiple spans and 241 cited noncontiguous spans.

For each agreement separately, I embedded the 17 fixed hypotheses with the BGE retrieval prefix, ranked normalized CLS embeddings by cosine similarity, and compared the selected passages with the gold spans **after ranking**. The first method encoded individual candidate spans. The second packed consecutive complete spans up to 200 BGE tokens, carrying the last span into the next window when possible. An oversized individual span stayed intact. The largest encoded window including special tokens was 324 tokens. No generator, graph or paid API was used.

| Passage strategy | Median unique BGE tokens returned | At least one annotated span | All annotated spans | All spans when multiple were needed |
|---|---:|---:|---:|---:|
| Top 5 individual spans | 224 | 442/614 (72.0%) | 220/614 (35.8%) | 24/341 (7.0%) |
| Top 10 individual spans | 447 | 530/614 (86.3%) | 305/614 (49.7%) | 67/341 (19.6%) |
| Top 3 overlapping passages | 497 | 475/614 (77.4%) | 334/614 (54.4%) | 124/341 (36.4%) |
| Top 5 overlapping passages | 770 | 546/614 (88.9%) | 436/614 (71.0%) | 195/341 (57.2%) |

**Interpretation.** In the final row, 110 checks had some evidence and missed the rest, while 68 had none. That distinction guides the design. Following a link can help when one end is already present. Cases with no starting point may need a better search query or a second retrieval strategy.

These are retrieval diagnostics with different context budgets. The dataset sometimes marks redundant evidence. Missing an annotated span can leave enough information for the correct answer. Retrieving every span can still lead to an incorrect answer. The 423 unmentioned cases have no evidence to recover and must be included in final classification accuracy. The diagnostic cannot establish the size or direction of a graph accuracy gain.

### Three development examples worth keeping

1. **A real exception survives stronger chunking.** In [Universal Hospital Services and Emergent Group, §9](https://www.sec.gov/Archives/edgar/data/1021097/000104746911001653/a2202345zex-99_d10.htm), a written request triggers return or destruction. Files created by routine automated backups are excepted and remain confidential. In development document 547, check `nda-20`, the main rule ranked first. The exception ranked 18th alone and sixth with larger windows. A graph should follow the exception even when the vector cutoff is five. The interview question is whether the reviewer would trust an answer that included the rule and omitted the backup condition.
2. **A definition is far from the permission.** In the [FLIR filing](https://www.sec.gov/Archives/edgar/data/1334303/000119312510204560/dex99e5.htm), a disclosure clause mentions Representatives. The defined group includes advisers. Notice and handling conditions matter. In document 595, check `nda-7`, the permission ranked fourth among windows, the definition twentieth. A term-to-definition link is more compelling than a diagram of two nearby sentences.
3. **A fair counterexample.** In document 37, check `nda-20`, an exception to return requirements ranked 26th alone and fourth with wider passages. The larger top-five baseline already recovered all four gold spans. Leave this in the demo materials so the audience can see where plain vector search works.

The companion archive includes per-check rank data, dependency versions, hashed inputs and a replay of the exploratory calculations. It is separate from the proposed hackathon evaluation.

## 4. A real demonstration of changing facts

Use three SEC exhibits for Avanir Pharmaceuticals and Otsuka Pharmaceutical. Make the state of the source collection visible. The following is a reading of the selected exhibits for a software demonstration. An actual decision requires a reviewer with the full transaction file.

| Document available | What a reviewer can trace |
|---|---|
| [Original, 13 May 2013](https://www.sec.gov/Archives/edgar/data/858803/000119312514441156/d837450dex99d2.htm) | Paragraph 1 describes the partnership purpose. Paragraph 7 specifies a two-year agreement and a five-year period of surviving obligations after termination. Paragraph 5 permits one compliance copy. |
| [First amendment, 16 July 2013](https://www.sec.gov/Archives/edgar/data/858803/000119312514441156/d837450dex99d3.htm) | The purpose adds AVP-783. The amendment says the change is deemed effective from 13 May. Paragraph 7 remains unchanged. |
| [Second amendment, 2 September 2014](https://www.sec.gov/Archives/edgar/data/858803/000119312514441156/d837450dex99d4.htm) | Section 3 replaces original paragraph 7. The agreement term becomes four years. The survival period stays five years after termination. This amendment also changes paragraphs 1, 2 and 8. |

Ask whether the agreement duration and the survival period both changed. Show the trace from amendment 2 §3 to the replaced paragraph 7, then compare its two separate time values. Switch to the purpose and reveal the retroactive wording in amendment 1. Finally open paragraph 5, which neither amendment in the demo replaces. Never reset an agreement's clock to the newest upload date. Avoid projecting an exact expiry date without resolving the referenced effective date and possible termination events.

This demonstration proves what the application displays for a specific record chain if implemented and checked. The ContractNLI score measures single-document review, so keep this example outside that score.

## 5. What to build

### The user experience

1. The reviewer opens an agreement and its identified amendments. A source list shows what is missing or undated. Use the benchmark's original text for evaluation and public filings for the live demonstration.
2. The first screen lists the 17 review questions in plain English with a source count and review status. A reviewer can jump straight to retention, disclosure, confidentiality scope or duration.
3. Each answer sits beside the relevant text. Show the controlling rule, the qualification, the path linking them and any unresolved reference. Selecting a step scrolls to the original evidence. For an unmentioned statement, show the search scope and missing support. Never invent a quote to explain an absence.
4. A version selector compares the previous and current answers. The analyst can export a short review memo with document IDs, paragraph numbers, excerpts and unresolved issues. Add a reviewer decision only if time permits.

### The smallest useful graph

| Relationship | Role in answering |
|---|---|
| Agreement → contains → clause → contains → span | Limits retrieval to the correct transaction and points to an exact text range |
| Clause → uses → term → defined by → clause | Resolves words such as Representatives, Purpose and Evaluation Material |
| Clause → imposes → duty → applies to → party | Distinguishes the receiver from the discloser |
| Qualification → limits → duty | Finds conditions, exceptions and carve-outs by following the incoming edge |
| Clause → refers to → clause | Recovers explicit cross-references, including a list item's governing introduction |
| Amendment provision → replaces → clause version | Identifies what changed and preserves the older wording |
| Duty → survives → termination event | Separates the agreement's duration from obligations that continue afterward |

Use IDs scoped by agreement, version and paragraph. Two contracts that call a person the Receiving Party cannot share an identity by default. Preserve source file, clause identifier, character offsets, exact text hash, validity dates, ingestion time and extraction method. Reject extracted evidence if its text cannot be mapped back to the cited version. Flag ambiguity when multiple clauses claim priority.

### Implementation sequence

- **Stack.** A Python service and small web interface are enough. Use the official [HydraDB container](https://github.com/hydra-db/hydradb#run-with-docker) on a local directory, with an explicit [HydraDBStore](https://github.com/hydra-db/selfgraph/blob/main/docs/backends.md) connection over Bolt. The [v0.5.0 release](https://github.com/hydra-db/hydradb/releases/tag/v0.5.0) and [Python SelfGraph 0.3.0](https://pypi.org/project/selfgraph/0.3.0/) are candidates to pin. The README publishes an ARM64 image. Docker responded on this Mac during research. This combination still needs an actual write, retrieval, restart and history check at kickoff.
- **Text into the graph.** Use SelfGraph's `insert.text` with source IDs, an extraction schema and the selected LLM. Give it only source text, no benchmark labels or gold references. Use deterministic parsing to supplement headings, explicit paragraph links and offsets. Preserve the text source even if the graph extraction fails. Fail visibly on missing HydraDB or accidental fallback to another database.
- **Evidence retrieval.** Use BGE for both systems. The graph method starts with the same dense results. Use their stable IDs to enter the graph, then expand one or two typed hops, including reverse links to exceptions. Rank and deduplicate source spans, resolving version scope first. Keep the starting rule and its relevant qualifier together. Fill spare budget with dense results. Log which edges brought in each extra passage. Build a readable path from the returned data.
- **Answering.** Feed both answer models the same instructions and format. For the primary experiment show only selected source text and identifiers in the same ordering convention. This isolates passage selection from added summaries or explanations. Validate that each cited span was actually supplied. The product can show the underlying graph separately. Abstain for an unresolved cross-reference or missing amendment in the product. Count a failure or an abstention as incorrect when a benchmark prediction is required. An unmentioned label is a real benchmark category, distinct from a system failure.
- **Cost control.** Extract once per agreement or coherent section and reuse the graph for all 17 checks. Measure ingestion time on ten documents before scheduling the full run. The database adapter can partially apply a failed batch. Keep an ingest manifest, verify completeness and isolate retries. Avoid an LLM call per edge or per traversal step.
- **Licensing.** [HydraDB v0.5.0](https://github.com/hydra-db/hydradb/blob/v0.5.0/LICENSE) lists Elastic License 2.0 and [SelfGraph](https://github.com/hydra-db/selfgraph/blob/main/LICENSE) lists Apache 2.0. Read the specific database terms before offering a managed service. Attribute the CC BY 4.0 benchmark and separately check rights to redistribute source filings. A real customer pilot would need confidentiality, access, retention and provider-data controls.

## 6. The experiment that should decide the submission

**Primary question.** Across the 2,091 official ContractNLI test decisions, how many additional questions does the same LLM answer correctly when links change its evidence selection?

1. Use the official 423 training documents for examples or prompt development. Use the 61 development documents to tune both retrievers. Freeze prompt, split hashes, chunking, candidates, graph expansion policy, model version, temperature, reasoning settings, response limit and evidence budget before scoring the 123 test agreements. Each question is scoped to the specified NDA for both systems.
2. Strip annotations from sources for both indexes. The candidate boundaries are shared inputs. Separate labels, selected evidence, gold class and case-specific question-to-passage links into the scorer. Give both methods the same original hypotheses. Preserve an audit of the files each stage read.
3. Test several sensible vector settings on development data, including overlapping passages and adjacent text. Keep the strongest fair dense configuration. Compare it with the dense-seeded graph at the same evidence budget, measured using the answer model's tokenizer. One possible starting cap is 1,000 evidence tokens. Record actual consumption.
4. Add a control that expands adjacent paragraphs without relationship edges. This helps detect a gain from simply adding neighboring text. Compare against the full document where it fits as a separate cost and accuracy reference. A document may be short enough that this wins. Do not present a small subset as a full test result.
5. Record accuracy across all checks, macro-F1 across the three classes, contradiction recall, citation validity and the official evidence ranking metric where possible. The [paper](https://aclanthology.org/2021.findings-emnlp.164.pdf) and [official evaluation code](https://github.com/stanfordnlp/contract-nli-bert) define the published metrics. Show evidence coverage as an additional diagnostic. Never substitute it for the accuracy requirement.
6. Compare paired wins and losses. Report the absolute accuracy change in percentage points. Estimate a 95% interval by resampling agreements with all 17 checks together, since answers on the same NDA are correlated. If it straddles zero, describe the gain as uncertain. Include wrong answers from both systems and classification failures that persisted despite correct citations.
7. For latency, time the complete path from receipt of the question to validated answer, including retrieval, generation, retries and citation checks. Report mean, median and p95, and separate the one-time indexing cost. Alternate method order, use the same concurrency and log cache policy, rate limits and errors.
8. For cost, use actual token usage including billed reasoning and retries. Show query-only cost and all-in cost per question. Divide each method's own extraction, embedding and indexing cost by the number of scored questions, then add query cost. Report local hardware, runtime and any independent estimate of infrastructure expense. Paid-equivalent estimates and actual invoices are different quantities.

### Budget before building

At the [published standard text rates for Gemini 3.1 Flash-Lite](https://aistudio.google.com/docs/pricing#gemini-3.1-flash-lite), $0.25 per million input tokens and $1.50 per million output tokens, an assumed 1,500 input and 100 billed output tokens cost **$0.000525 per question**. Two answer methods on 2,091 cases each would use 4,182 calls and about **$2.20** in generation. This illustration excludes graph ingestion, development, controls, retries, compute and storage. It is neither a measurement nor a promise of model quality. Confirm access, daily quota and throughput at kickoff. At 10 requests per minute the two main runs alone take about 7 hours. At 60 requests per minute they take about 70 minutes, before overhead.

### What the future `make eval` should do

A clean checkout should verify data hashes, start an isolated pinned HydraDB, check the store identity, create both indexes, run the configured methods on the full official split, score the outputs and regenerate the table and per-case audit files. Emit a manifest with software revisions, model IDs, limits, prices, seeds and hardware. Save prediction and timing logs without keys. Separate offline rescoring of recorded outputs from live inference. A fresh hosted model run may vary in both latency and answers. For exact score auditing, retain the original raw predictions.

**Decision after the first development run.** Inspect vector misses, graph wins and graph regressions. Continue if linked definitions or exceptions change the actual label often enough to offset displaced good text. If only evidence improves, tune the expansion on development cases and recheck. If a strong vector baseline still wins, publish the result honestly and do not claim the accuracy requirement was met.

## 7. A commercial story the team can test

The first customer to approach is a small outsourced commercial legal team reviewing incoming NDAs for several B2B companies. The end user is the contract analyst. The buyer could be the practice lead responsible for turnaround and consistency. A narrow pilot starts with a historic set of reviewed public or appropriately authorized contracts. The analyst compares the tool's memo with their normal checklist and records time, corrections and missed exceptions.

There is existing competition. [Spellbook](https://help.spellbook.legal/en/articles/15656286-comprehensive-review) already reviews against playbooks. [Common Paper](https://commonpaper.com/pricing) advertises contract platform plans at $50 and $100 per user per month, and its [2026 benchmark](https://commonpaper.com/resources/2026-saas-contract-benchmark-report/) covers more than 16,000 signed agreements of several types. This supports the relevance of the workflow. It does not establish customer demand for this particular product.

**The sales proposition** is a verifiable answer to a disputed point and a list of decisions affected when a new amendment arrives. Test a $49 per reviewer per month pilot. If one analyst handles 40 NDAs monthly and saves six minutes each, the gain is four hours. At that volume, $49 breaks even at $12.25 per hour of saved work, before other costs. All of these assumptions need a buyer interview.

A practical pilot would measure time to a reviewer-approved answer, missed material exceptions and the fraction of citations the reviewer replaces. Ask reviewers for their last missed exception, the current review volume, what they check after receiving a new version, and whether they would pay for a small evaluation. Never report interview or willingness-to-pay claims that have not occurred.

## 8. Forty-eight hours

| IST | Priority | Exit condition |
|---|---|---|
| Dec 13, 09:00–12:00 | Verify stack, API limits and data isolation | One genuine text insertion into HydraDB via SelfGraph produces a persistent, cited relationship. |
| Dec 13, 12:00–18:00 | Dense baseline and scoring | The development set runs with costs, timing and error logs. |
| Dec 13, 18:00–Dec 14, 01:00 | Graph extraction and retrieval | At least one real definition and exception path changes the supplied evidence. Measure gains and regressions. |
| Dec 14, 01:00–09:00 | Rest and unattended processing as appropriate | Ingestion checkpoints and failure logs make recovery straightforward. |
| Dec 14, 09:00–14:00 | Final development comparison and freeze | Both methods are fixed. Start the official evaluation early enough for the measured quota. |
| Dec 14, 14:00–21:00 | Product and customer demonstration while evaluation runs | Source viewer, traces and an amendment replay work on the three public exhibits. |
| Dec 14, 21:00–Dec 15, 06:00 | Verify reproducibility, rest and prepare results | Fresh setup checked, recorded scores reconciled and failed cases disclosed. |
| Dec 15, 06:00–09:00 | Delivery buffer | Short demo, clear method and confirmed submission before the deadline. |

Use one strong demo path. Start with the backup exception, open the actual source, then show the agreement and survival periods changing independently. End with a single table of measured accuracy, cost and latency, one example where the graph lost, and the pilot buyer. Leave general-purpose chat, broad PDF support, billing, a large graph canvas and auto-redlining for later.

For the optional contribution prize, [SelfGraph's contribution guide](https://github.com/hydra-db/selfgraph/blob/main/CONTRIBUTING.md) requires maintainer approval of an issue before a PR. A reproducible extraction or evidence problem encountered during the build is a better candidate than an unrelated change. This remains secondary to the benchmark.
