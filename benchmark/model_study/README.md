# Qwen3 answer model study

Does a larger reader make better use of graph retrieval? This is a **development diagnostic** following the completed ContractNLI test. Previous retrieval research examined development annotations. This split cannot establish a new held-out win. The product and the original test still use Qwen3 1.7B.

## Outcome on the registered development run

Open the [observed tables](observed/results.md) and [per-question measurements](observed/questions.csv). Both sizes used identical rendered prompts and source ranges on all 3,111 paired calls. Both ledgers were sealed before scoring. An offline replay of the protected inputs reproduced comparison SHA-256 `c1e5261d496bcd335ee0f11d04149ce35ac358d6c4d5fc4c8a9f5885cafe939a`. The formatted public copy has the same data and a distinct byte hash in [checksums.json](observed/checksums.json).

The graph arm gained 80 correct answers going from 1.7B to 4B, while vector gained 69. The difference of 11 answers is +1.06 percentage points, with a paired agreement-level interval from −0.96 to +3.18. The evidence for a reader improvement is stronger than the evidence that it favors the graph. At 4B, graph beat vector by eight correct answers and trailed hybrid by two. The model-independent training reference still led all six cells.

Across the 69 questions where graph retrieved all annotated evidence and vector did not, 4B graph got 35 right against 26 for vector. In the 417 questions where both retrieved everything, graph got 204 right against 207. Of the 486 annotated checks with full graph evidence, the 4B reader still missed 247. Neither graph reader identified more than one of 95 contradictions. This rules out a simple explanation in which retrieving more marked text automatically solves the task.

A local model call costs zero in metered API fees. The graph mean rose from 1.09 to 2.67 seconds. The experiments shared the host with local development activity and ran in fixed order. The table includes p95 and preparation costs. Leave model selection open pending a safer reading approach and a new evaluation.

## Reproduction

Use the Apple Silicon [benchmark environment](../README.md). From the repository root, with Python 3.13, Docker Compose and curl available, run these commands in order. Choose a new output folder for each live run.

```sh
make model-study RUN=benchmark/results/qwen-dev
make model-replay RUN=benchmark/results/qwen-dev
make model-report RUN=benchmark/results/qwen-dev
```

The first command provisions the isolated evaluation graph, verifies the small weights, downloads and verifies about 2.26 GB of additional weights and configuration, runs both models locally and exports a report. Allow several hours. The second command verifies the seals and recomputes both model summaries, both scored ledgers, the two training references, measurement maps and joint statistics without calling either model. The last command replays and exports a shareable report in `model-report/`. Existing, different reports are protected against replacement. An interrupted run keeps its files. There is no resumption from a partial score.

To reproduce the official run **and** this separate development study from scratch, use `make eval WITH_MODEL_STUDY=1 RUN=benchmark/results/reproduction`. The two folders will be `reproduction` and `reproduction-dev-models`. The original `make eval` default remains the official 1.7B test. The standalone study never requests test data.

## Fixed design

[plan.json](plan.json) specifies the input digests, weights, endpoints and failure policy. [study.lock.json](study.lock.json) pins the plan, runner, decoder checks and analysis. The runner also verifies the original benchmark lock. Study fingerprint `136b585d0ffb277828fbd4c664ba90b1955f114b44217acfd79bd8e4ef2e395e` is the SHA-256 of the canonical JSON lock object. This is a local record of choices before inference. It does not constitute a third-party preregistration.

1. Compare [MLX Qwen3 1.7B](https://huggingface.co/mlx-community/Qwen3-1.7B-4bit) and [MLX Qwen3 4B](https://huggingface.co/mlx-community/Qwen3-4B-4bit) at the same 4-bit quantization and group size. Both support the original tied output projection. Verify tokenizer files, non-thinking chat template, single-token choices, and native versus projected logits on synthetic text, including cached citation digits. The projection check requires matching top choices and absolute logit differences at most 0.125 on the constrained tokens.
2. The trusted preparation process verifies raw train and development inputs and makes two copies of the same sanitized inference inputs. All 61 agreements and all 17 hypotheses are required. The model process receives only the sanitized agreement and hypothesis through the original engine. Training supplies the per-statement majority reference. The application code separates preparation, inference and scoring by process and file conventions. It does not sandbox dishonest code.
3. Run 1.7B, then 4B, in separate processes. Each independently builds the index and uses the same frozen retrieval, prompt, decoding, timeout and validation. Vector uses BGE alone. Hybrid uses BGE and BM25 plus a list introduction rule. Graph expands the hybrid search through verified SelfGraph relationships stored in HydraDB. Only the ordered, numbered source passages enter the answer prompt. Each method is limited to 800 unique BGE source tokens. The query order rotates methods using seed 70. Each call is timed separately. No cross-arm prediction reuse or model retries.
4. Seal all 6,222 predictions before the scoring process joins annotations. Incorrect and invalid answers remain in each run. An incomplete pair, missing attempt, mismatched input token count, different ordered passages or offsets, or different rendered prompt hash prevents a matched claim. The checker requires 3,111 corresponding pairs across model sizes. Graph, hybrid and vector may legitimately choose different passages within each model.
5. Compute the primary estimate as the **change in graph advantage over vector retrieval** when moving from 1.7B to 4B. For each question, subtract vector correctness from graph correctness at each size, then subtract the 1.7B difference from the 4B difference. Average over all 1,037 questions. Bootstrap the paired differences by whole agreement using 2,000 resamples and seed 70. Report the 2.5th and 97.5th percentiles. An interval spanning zero leaves the direction uncertain.
6. Also compare against hybrid to isolate expansion, compare model sizes within each method and report macro F1, contradictions, citation overlap and unannotated questions. Separate recovered evidence from displaced evidence. Only the primary comparison was chosen as the main estimate. Other contrasts and subgroups are exploratory. Answer changes may come from distractors, passage position, classifier behavior or other differences. This design cannot identify which word caused a prediction.

## Reading the files

The protected run directory includes `registration.json`, `paired.seal.json`, the two original-format runs, and `comparison.json`. Retain that directory locally for exact replay. The shared report contains aggregated scores, a per-question ledger with paired correctness, timings, metered charges and coverage, and file hashes. It excludes contracts, prompts, gold labels, graph payloads and source offsets. The check for a valid citation only verifies its position in the retrieved evidence. Citation overlap with a gold passage is a separate metric.

Wall-clock latency varies by load and model order. Each question includes retrieval, decoding and validation. Setup time is separate. Both models use local MLX. Metered API charges exclude hardware, electricity and hosting. No model weights or contract text are distributed with the source.
