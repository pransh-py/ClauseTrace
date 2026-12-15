# ClauseTrace evidence reader

A reviewer needs to check whether the receiving party may retain a copy. A return clause can sound decisive on its own. An exception about backups can sit several paragraphs away. ClauseTrace expands the candidate passages through documented links, reads their original wording and points the reviewer to the passages behind the verdict. A path shows why a passage was selected. It does not prove the interpretation.

[Official test](observed/test/README.md) · [Development](observed/dev/README.md) · [All official rows](observed/test/questions.csv)

## Reproduce

Use Python 3.13, Docker Compose v2, curl and an Apple Silicon Mac with MLX. Start Docker and run these commands at the repository root. The first run downloads the pinned models and dataset and fits two small heads on the training split. No paid inference account is required.

```sh
make setup
make audit
make eval RUN=benchmark/results/new-test
make evidence-replay RUN=benchmark/results/new-test
```

Plain `make eval` chooses a timestamped output directory. A new run requires a fresh destination. It creates a dedicated HydraDB service on loopback port 17694. Change `EVIDENCE_PORT` for a local conflict. The benchmark service contains public data only. Do not use it for customer contracts.

For the complete sequence including development, start with `make evidence-dev RUN=benchmark/results/new-dev` and follow with the test command. Both must use the same training receipt. To train independently from scratch, set `EVIDENCE_DIR` to a new absolute directory for both commands. No answer cache, prior exports or official predictions are read by training or inference. The training checkpoint is reused after validating its digest, training input, recipe, epochs, seed and counts. Fresh hardware and numerical kernels can change the fitted weights and timings. Compare the checkpoint digests before comparing runs.

- `make evidence-verify` checks the two published exports, their ordering, identical training receipts and per-question ledgers. It needs the observed reports from an archive that includes results.
- `make replay RUN=...` verifies the seals and recomputes the stored summary from a raw run.
- `make evidence-replay RUN=...` additionally rebuilds inputs from pinned bytes and re-scores the raw predictions. It compares the summary, per-answer rows and training-majority reference byte for byte and regenerates the export and a private source viewer.
- `make eval-original` runs the [first comparison](../official/README.md) with the original generative reader. The original lock and scorer are unchanged.

## What is learned

[ContractNLI](https://stanfordnlp.github.io/contract-nli/) supplies the same 17 statements for each NDA. The [pinned data](../pins.json) contains 423 training, 61 development and 123 test agreements. The task labels are entailment, contradiction and not mentioned. The third is a labeled class. Failures remain in the denominator. This is a supervised, closed set of statements. The test split was used for the earlier comparison. We knew that aggregate result before this study. No individual test cases were used to design the reader or tune the retrieval rule. Pilot comparisons used a held-out group within training. Development and test share the [registered plan](plan.json), [code hashes](protocol.lock.json) and fitted checkpoint. Registration is a local record, without an independent timestamping service.

1. A frozen 4-bit Qwen3 1.7B encodes each claim and candidate passage independently. The implementation pools hidden states from three layers. Each passage can be reused across questions. No neighboring text enters its representation. Qwen acts as an encoder. The model generates no prose.
2. The ranker learns how likely a passage is to provide evidence. It sees no polarity target. The shared classifier scores entailment and contradiction separately for a claim and each retrieved passage. It sums the evidence mass per class and compares each sum with an explicit null outcome. The highest-scoring source and up to two close alternatives can be cited. Every non-null answer requires a retrieved citation. Passage count can affect these sums.
3. Both heads learn bilinear projections with text inputs only. The training objective uses evidence locations and document-level labels. Training uses 7,191 labeled pairs. It does not take question numbers, document IDs, test annotations or hand-written answer mappings as features. The reader never sees a retrieval score, an edge, omitted passages or another method's predictions.

## What the comparisons isolate

| Method | Candidate selection | Reader |
|---|---|---|
| Vector | Original BGE cosine window ranking and original packing | Shared Qwen and decision head |
| Hybrid | BGE plus BM25 reciprocal rank fusion, a candidate pool covering twice the token budget, then trained relevance ranking | Same |
| Graph | Same hybrid policy with verified source-scoped relations, topic entry points, one structural hop and promotion of nearby qualifiers | Same |

All methods use the same document, question and 800 BGE source-token ceiling. The order of method calls rotates with a seeded schedule. SelfGraph ingests the text using its local extractor and a deterministic NDA relation extractor. HydraDB stores the result. The engine checks each relationship ID, type and both endpoints against a namespace-scoped Cypher readback before using the snapshot. Edges guide retrieval. The decision head reads the selected text in source order and cannot jointly reason over a graph of exceptions.

Graph minus vector is the primary system comparison. It combines lexical search, learned reranking and graph selection. Graph minus hybrid measures the incremental effect of enabling the relationships. All gains and losses are paired on the same question, with 2,000 bootstrap draws of whole agreements. A confidence interval crossing zero does not establish a reliable advantage. The complete-evidence interval is a descriptive diagnostic. The reference that predicts the most common training label per statement reads no sources.

## Evidence and costs

`registration.json` binds the plan to the training receipt before prediction. A separate preparation process checks data bytes, strips annotations and saves them for the scorer. The prediction process receives the sanitized documents and hypothesis texts. This is process separation on one machine, without a separate operating-system access policy. The run seals predictions, setup, model metadata and sanitized input before launching the scorer. The export records hashes for the launcher and reporting code as well.

`public/questions.csv` reports correctness, source tokens, elapsed milliseconds, metered USD, setup allocation through total cost, and evidence flags for every method and question. Missing evidence flags denote statements without annotated sources. The local inspector includes the actual documents, source offsets, paths and answer keys. Keep `inspect-local.html`, inputs and raw ledgers outside the public release. Report checksums detect drift. They provide no third-party attestation.

Question timing includes claim encoding, retrieval, classification and response validation. The claim-token counter excludes document encoding. The setup-inclusive mean adds each method's model startup, input preparation and index time divided by its question count. Each method pays for its own full share of document encoding. Graph also pays for extraction and readback. Local GPU, CPU, energy and hosting remain unpriced. Training time is reported separately. The asynchronous timeout is checked by Python and cannot interrupt a blocked native call.

## Try it on public or redacted files

```sh
make evidence-train agreement-deps local-ocr
.runtime/venv/bin/python -m scripts.nda_checklist original.pdf amendment.docx --as-of 2026-10-01
```

Use `--effective 1=2025-01-01` to supply a verified date for the first file, or repeat for other files. `--json` includes all retrieval paths, zero-based passage indices, cited fragments and amendment instructions. File numbers start at one. Text offsets are half-open ranges in extracted text. Output can contain agreement wording. Do not redirect it into shared logs.

The command allocates an isolated review graph, asks the existing contract pipeline to compute the clause versions at the cutoff, reassembles each passage from its source fragments and checks the surviving ranges. It sends that dated text to the same graph engine and checkpoint used here. Ambiguous histories, unconfirmed dates, flagged OCR, unsupported renumbering and unverifiable fragments require manual review. The command requests removal of its container and temporary key at exit. It makes no secure deletion guarantee. Use only public or redacted material. No automatic decision authorizes disclosure.

The published benchmark tests single agreements and the supplied statements. It does not measure timeline reconstruction, arbitrary legal questions, confidential upload readiness or the separate generative web claim checker.
