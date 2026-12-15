# ClauseTrace benchmarks

Run `make eval` for the [current registered evidence reader](evidence/README.md). It fits on training data, executes the full official test, seals predictions and rebuilds the measurements. Use `make evidence-dev` for development and `make evidence-verify` to check the paired published reports.

## Original generative comparison

The commands and historical diagnostics below describe the original protocol.

From the repository root, install Python 3.13, curl and Docker Compose v2. Start Docker. The validated target is Apple Silicon. All dependencies, weights, the database image and the dataset revision are pinned. [Full setup](../docs/RUNBOOK.md) · [Architecture](../docs/architecture/ClauseTrace.excalidraw)

```sh
make test
make smoke RUN=benchmark/results/train-smoke
make dev DOCS=2 RUN=benchmark/results/dev-smoke
make eval-original RUN=benchmark/results/official-run
make replay RUN=benchmark/results/official-run
make report RUN=benchmark/results/official-run
```

Plain `make eval-original` uses a new timestamped directory. A limited test split is forbidden. The live command provisions the isolated graph, checks `protocol.lock.json`, verifies dataset and model bytes, runs the three arms, seals and scores all attempts and generates `report/`. The last step runs a separate fixture audit with the public development graph. Inspect the exact program in the [Makefile](../Makefile).

The [original ContractNLI split](https://stanfordnlp.github.io/contract-nli/) comes from the [pinned public mirror](pins.json). Training and development use independently recorded SHA-256 values. Test file size and Git blob SHA-1 were locked from tree metadata before the run. Its SHA-256 is recorded during preparation.

Preparation runs in a separate process, writes an allowlisted document file containing only ID, text and candidate ranges, and places gold and training-majority values in `scoring/`. The engine receives only sanitized documents and one hypothesis per call. Only the separate scorer parses gold after all A/B/C predictions have been sealed. This is input/process separation for trusted application code, not an operating-system sandbox against a malicious engine.

## Saved run and interpretation

| File | Meaning |
|---|---|
| `prepared.json`, `manifest.json` | Dataset hashes, exact question denominator, code fingerprints, engine/model configuration, fixed seed, bootstrap draws, platform and timing policy. |
| `predictions.jsonl`, `predictions.seal.json` | One immutable terminal row per question and retrieval arm; hashes prevent unnoticed edits. Failed calls remain rows. |
| `setup.json` | Standalone index allocations per document/arm, shared setup time and separately observed physical indexing time. |
| `scored.jsonl` | Joined gold, correctness, evidence coverage, query cost, per-question setup allocation and end-to-end latency. |
| `reference.jsonl` | Predictions from the complete training split's per-hypothesis majority, including when the selected run is a one-document smoke test. Ties use Entailment, Contradiction, NotMentioned in that order. |
| `summary.json`, `measurements.json` | Accuracy, fixed-three-class macro-F1, contradiction recall, coverage, citation validity, charges, latency and paired comparisons, with the producing input/run mapping. |

Each retrieval question has one denominator slot, regardless of retries or failure. Charge totals are reconciled against the attempt ledger. Unknown billing or an exception without reliable usage produces a null total and incomplete-accounting flag; known charges remain separately visible. Index setup cost is divided by the full selected question count, including failed questions. Every scored row carries that allocation. Setup time includes common preparation and engine initialization plus each standalone arm's reported indexing time. A/B/C run sequentially with seed-rotated order. Latency covers the call and validation through success or failure, including any engine retries. The 300-second asyncio timeout requests cancellation; synchronous backend code must cooperate to enforce it promptly.

Dollar figures are **reported metered charges**, not the price of owning or operating local hardware. Local compute is timed but unpriced; a locally hosted model can therefore report zero metered USD. `Engine.setup()` must make no unreported metered calls; `index()` must include every setup charge in its returned standalone allocations. The separately reported physical runtime must not be confused with the sum of duplicated standalone allocations. The label-only majority reference has no answer-model charge; its lookup latency is not measured as a retrieval arm.

The fixed percentile rule linearly interpolates between sorted observations. Paired intervals resample whole agreements, retaining all their questions, for 2,000 draws with seed 70. Complete evidence coverage uses gold spans only during scoring; it is independent of label accuracy. Citation validation checks IDs and scope, not semantic support. Every NotMentioned check stays in the accuracy denominator. A partial, duplicate, changed-source or unsealed prediction file is rejected. The 800-token cap counts unique source passage tokens with the pinned BGE tokenizer. Qwen prompt tokens are counted separately. Index preparation verifies HydraDB ingestion before any arm runs. A setup failure can affect all methods even though vector and hybrid retrieval do not query the graph.

This runner's measurement manifest covers its current run. Regeneration of historical research figures is a separate release-orchestration responsibility described below; these figures are not silently relabeled as fresh harness results.

## Where recording is allowed

The records and replay rules below apply only to an offline ContractNLI run. Share the retrieval and answer code across modes. Give the runner its own process, credentials, graph, storage and model configuration. Accept inputs only from the locked dataset manifest. The runner has no access to review workspaces. Neither web deployment can start the runner, select its model credentials or enable its recorder.

Under the [private review design](../docs/adr/0002-session-only-review.md), no user file, digest, question, graph, model exchange, failure payload or review result may enter a benchmark, training set, replay archive or public example. Test this with synthetic identifiers in a private session, including a failed extraction. Check the output directories and logs for leakage. Run that check outside the official experiment. ContractNLI scores cannot establish session isolation or deletion.

## Benchmark and frozen choices

Use [ContractNLI](https://stanfordnlp.github.io/contract-nli/) by Koreeda and Manning with its [published task and evaluation](https://aclanthology.org/2021.findings-emnlp.164/). Use the original 423/61/123 agreement splits and 17 hypotheses. Score every one of the 2,091 official checks per arm. Do not substitute a subset or a custom split.

A prior exploratory retrieval study used training and development annotations. Its examples are known diagnostics. They cannot establish performance on unseen data. Exclude demo overrides, reviewer-entered facts, deal-specific mappings and source-specific rules from the experiment. Keep the public demo and official evaluation in separate namespaces and output directories. Never join an evaluation NDA to another agreement, the public exhibits or a stored user decision.

1. Select general retrieval and packing parameters on training data. Document the development results already seen. Predeclare one primary graph configuration and a fixed set of diagnostic ablations. Before the formal comparison, pin the source revision, dependencies, extraction schema, candidate limits, prompts, model identifiers, decoding, token caps, seed, timeout, retries, metric code, price schedule and primary comparison. Publish the manifest hash with results.
2. Feed only document text, candidate ranges and the supplied hypothesis to inference. The graph indexer receives the documents before seeing questions. Reject label fields, gold evidence, test-derived features, hand-built answers, per-document branches or hypothesis-to-label lookups. Train-majority predictions are a separately reported reference only. Keep the scorer separate from the indexing and prediction processes.
3. A uses cosine-ranked BGE windows. B combines BGE and BM25 with reciprocal rank fusion and a fixed list-introduction rule. C applies verified HydraDB relationships and SelfGraph evidence to B’s candidates. Use identical documents, segmentation, token counting, ordering convention, answer model and prompt for A, B and C. Supply only the selected raw spans and local IDs under an 800 unique source-token cap. Log paths separately. Charge all inference calls and graph construction, including failed attempts.
4. Prevent retries from becoming answer selection. Retry only declared transient failures under the same policy and include their full time and cost. Record malformed answers as incorrect. No manual rescoring, removing hard rows, or selecting the best run. Release all disagreements and any unexpected failures. Never use a verdict from one arm as input to another.
5. Check the prespecified arms on development. Freeze before official predictions. If an infrastructure failure interrupts a run, retain the failed evidence, disclose the reason and use the unchanged manifest for a documented restart. Never retune on test feedback.

## Repository layout and release integration

| Path | Responsibility |
|---|---|
| Root `Makefile` | `make eval-original` runs a clean official comparison. `make replay` recomputes reports from a saved run. |
| `benchmark/pins.json`, run `manifest.json` | Pin dataset bytes and the executed code, engine settings and run policy. A release-level lock must freeze all generating stages before the official run. |
| `benchmark/prepare.py` | Verify downloads, preserve offsets, export sanitized inputs and isolate answer files for scoring. |
| `benchmark/run.py` | Build fresh indexes, invoke the same Retriever and Answerer as the site, capture attempts and seal predictions. |
| `benchmark/score.py` | Join frozen predictions with gold, validate denominators, calculate paired metrics and produce reports. |
| `benchmark/tests/` | Exercise split isolation, forbidden inputs, token limits, citation scope, duplicate detection, replay and accounting without a model or official test data. |
| `benchmark/results/<run-id>/` | Persist manifest, timings, usage, per-arm predictions, paths, failures, aggregate tables and paired differences. Publish only legally redistributable, sanitized artifacts. |

## Acceptance from a clean checkout

1. Follow the documented runtime and provider setup using local credentials. Verify data rights and versions. Build the pinned environment and run `make eval-original` without precomputed graph or answer caches.
2. Confirm one terminal prediction or explicit failure per document, hypothesis and arm. Expect 6,273 terminal records for A/B/C plus 2,091 reference predictions. Use a consistent, seed-rotated arm order. Capture every attempt separately.
3. Report three-class accuracy, macro-F1, contradiction recall, complete annotated evidence coverage, citation validity, paired wins and losses, and document-clustered 95% bootstrap intervals. Predeclare the resampling seed and draw count. Include all NotMentioned checks in accuracy, and only checks with annotated evidence in coverage.
4. For each arm publish total setup seconds and charges, mean query cost, setup-amortized cost per question, mean/p50/p95 latency, timeout counts and per-question records. Record wall time from query entry to validated result or terminal failure. Distinguish metered spend, local compute and any assumptions.
5. Confirm the replay reproduces the table from stored records. A fresh model run may vary. Include an uncertainty statement if the interval for the paired gain includes zero. Report C against A and B whatever the outcome. Do not present the release rehearsal or the five public-scenario rows as official accuracy.

Only the offline scorer can read the gold labels. Keep the benchmark’s provider settings and measurement logs out of both web deployments.

## One row per question, including failures

The key is `(run_id, split, agreement_id, hypothesis_id, arm)`. Require exact key-set equality with the official manifest. Reject missing or duplicate records. Each of A, B and C has exactly 2,091 terminal records. Keep gold physically separate until predictions are sealed.

| Record group | Required information |
|---|---|
| Comparability | Text and segmentation digests, model revision, prompt template digest, decoding settings, source-token cap and ordering. Check equality across A/B/C before scoring. |
| Evidence | Retrieved span IDs, offsets, reason for inclusion, source path, cited IDs, validation result and selection budget consumed. |
| Outcome | Predicted class or terminal failure, retry count and failure reason. The scorer adds correctness and the paired change after sealing. |
| Metering | Every attempt’s token categories, cache billing, other fees, pricing revision, wall time, setup allocation and any unreported usage. |
| Timing | Start and end on one monotonic clock, retrieval and generation times, retry delays, final elapsed milliseconds and terminal timeout state. |

For each question sum every attempt’s charges, including failed billable calls. Do not silently price missing usage at zero. Flag incomplete accounting until reconciled. Divide each arm’s entire setup cost by 2,091 and add that amount to each query charge. Attribute the indexes each arm requires at their standalone cost, even when a shared build avoids doing work twice. Reconcile shared physical spend separately to prevent double counting. Compute mean query charge, fully loaded cost and mean latency over all 2,091 rows, never just successful answers or the number of model calls. Measure end-to-end latency including queueing after entry, generation, validation, retry waits and backoff through terminal success or failure.

Official graph building must be fully automatic. Freeze entity resolution, relation selection and source matching. Validate provenance, endpoints, offsets and allowed scope mechanically. No human may repair a test graph, curate its edges, or alter extracted evidence. Use the pinned automatic extractor and identical LLM revision for all answer calls. Disclose calls and prices separately.

## Every reported measurement has a source

The prediction seal, manifest and measurement map identify the producing inputs. `scripts/report.py` regenerates scoring in a temporary directory, compares all three scored files byte for byte, then exports the aggregate table, full question ledger without source text or gold labels, and SHA-256 checksums. The first run can also be inspected locally with `make replay RUN=...` and `make report RUN=...`. A fresh live run receives its own ID and measurements.

Historical exploration, pilot assumptions and the public fixture are outside the official accuracy result. SelfGraph uses a deterministic local extractor. There is no LLM extraction charge. The official outcome is never used to change the frozen retrieval, model, decoding or scoring policy.

## Review disagreements

Use `make inspect RUN=benchmark/results/official-run` for an offline comparison with the gold labels, source passages, linked relation types and every retrieval arm. The viewer is written into the ignored run directory and embeds benchmark source text. Never publish it. The scored ledger and the original inputs stay local. After the separate workflow audit, `make stage RUN=benchmark/results/official-run` creates an allowlisted report, a per-question CSV without gold or contract text, run identity and the checksum index. It rejects partial official reports.

## Follow-up diagnostics

After the registered comparison failed to show an accuracy gain, we added a descriptive breakdown in `scripts/diagnose.py`. It replays the sealed records, checks all triples and writes `diagnostics.json` into the private run folder. The current `make eval-original` calls it after the registered scorer and the public-fixture audit. On the original run it was invoked separately using `make diagnose RUN=path/to/run`. No underlying predictions, labels, extraction rules or registered endpoints were changed.

The new counts distinguish a retrieved annotated span from an answer that cites one, and group checks that newly covered every annotated span under graph retrieval. These are post-hoc diagnostics. They do not replace overall accuracy or establish a causal explanation. A citation ID can be valid in the retrieved passage list while missing the annotated evidence. Agreement with an annotation alone cannot establish legal correctness.

## Offline judge tour and separate development study

Run `make judge` with a Python 3 Jupyter kernel, or use the [standard-library instructions](../notebooks/README.md). The notebook checks the released test ledger and redoes the headline arithmetic and agreement-level uncertainty. The registered raw runs remain separate.

For the matched 1.7B versus 4B experiment use [the development protocol](model_study/README.md). `make model-study RUN=benchmark/results/mlx-dev` executes the full 61-agreement development split with both sizes. To reproduce both registered workflows in one command use `make eval-original WITH_MODEL_STUDY=1 RUN=benchmark/results/reproduction`. Development outputs cannot replace test scores. The checked-in public example and alternative reader commands are outside both experiments.

## Where the official accuracy gap came from

The [judge notebook](../notebooks/ClauseTrace_Judges_Tour.ipynb) can reproduce this post-hoc partition directly from the published CSV. The updated `make diagnose` also verifies the sealed run and builds the same breakdown from the private scored rows. These descriptive groups cannot establish a causal effect because the order of text and surrounding passages can also change.

| Every marked passage recovered by | Questions | Vector correct | Graph correct | Graph net |
|---|---:|---:|---:|---:|
| Graph only | 145 | 28 | 37 | +9 |
| Both | 835 | 243 | 248 | +5 |
| Vector only | 50 | 7 | 7 | 0 |
| Neither | 158 | 39 | 23 | −16 |
| No spans annotated | 903 | 779 | 773 | −6 |
| Total | 2,091 | 1,096 | 1,088 | −8 |

On 181 contradictions where the graph found every annotated passage, the reader produced 163 unresolved readings, 11 supported readings and seven correct contradictions. It found two other contradictions outside that group. This additional table requires the sealed labels and can be regenerated locally through `make eval-original`. To preserve an earlier diagnostics file on an existing run, use `python -m scripts.diagnose path/to/run --output new-diagnostics.json`.

The graph expands retrieval. The reader receives only numbered source passages, so it must still interpret the relationships. This is one plausible limitation. There is no controlled estimate here of what explicit relationship labels would change.
