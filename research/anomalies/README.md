# ClauseTrace anomaly research replay

This folder reproduces the **training and development audit**. It is independent of the future competition application. There is no test data, graph, answer model, evaluation against the official test split or hosted model API. Python 3.13, macOS ARM64 and the CPU ONNX provider were used.

## Reproduce the numbers

From the research directory, review the source terms, then use these commands. They use curl to download two pinned public data files and the BGE model and tokenizer. The files are SHA-256 checked. No keys are needed.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python legal_input.py
.venv/bin/python score.py dev
.venv/bin/python score.py train
.venv/bin/python audit.py
.venv/bin/python impact.py
.venv/bin/python extra.py
.venv/bin/python manual.py
```

To recompute the tables without running local inference again, skip both score.py commands and manual.py. The included scores-dev.json and scores-train.json contain raw query-window similarities and candidate lengths. Output CSV files are overwritten by rerunning, so keep an original copy. Very close similarity ties can change across hardware or package versions. The audit includes a regression check comparing the original dev-windows.csv top-five coverage for each case. If numerical drift breaks the check, preserve both versions. The reference CSV can be moved aside to inspect new results separately.

## Methods and fields

Each document is processed separately. Candidate boundaries come from the public task. The embedding and ranking arms use the documents and hypotheses, with reference evidence only used for scoring. Dense retrieval is normalized BGE-small-en-v1.5 CLS dot product with the model retrieval prefix. Candidate windows hold consecutive complete spans with a target size of 200 BGE source tokens and one final span carried into the next group when possible. Token budgets sum unique span lengths without special tokens. Stored identifiers for documents follow ContractNLI. Span IDs and top-window IDs are zero-based. Evidence ranks start at one.

- **top5** uses five highest ranked dense windows and a variable number of tokens. This is only the earlier reference.
- **dense** selects full windows in rank order under 800 unique tokens, then fills spare space with whole spans from windows in rank order.
- **near** adds a span before and after each of the first two dense windows when it fits, displacing lower-ranked evidence if necessary.
- **lead** instead checks up to eight preceding spans for the closest colon-ended introduction before each of the first two dense windows. It is a punctuation heuristic, not actual legal parsing.
- **hybrid** uses the same 800-token selection with document-local BM25 (k1 1.5, b 0.75, lowercase alphanumeric terms, unique query words) and dense retrieval combined by reciprocal rank fusion with k=60. Dense rank breaks fusion ties.
- **both** combines hybrid ranking with the introduction heuristic.
- Per-question states are all, part, zero or silent. Silent is the benchmark's NotMentioned class with no evidence to recover. None of these states describes an LLM answer. The paired confidence intervals in methods.csv bootstrap documents within a split with replacement 2,000 times, using Python Random seed 70. These are exploratory and relative to dense. Rows are grouped by agreement to keep the checks from one contract together.
- **cases.csv** lists all 8,228 checks. The majority column uses the most frequent training class for that question. It is a separate label-only diagnostic. Gaps and missing cues refer to the earlier top-five method. The cues are regex flags only.
- **methods.csv**, **topics.csv** and **lengths.csv** give method, topic and length summaries. max_score_auc is the probability, counting ties as half, that the highest dense similarity on a check with evidence exceeds that for an unmentioned check of the same type. The no-document majority calculation is printed by audit.py.
- **pairs.csv**, **profiles.csv** and **scenarios.csv** record paired question patterns. E = Entailment, C = Contradiction and N = NotMentioned. same_first refers to an identical first dense window, not to identical answers.
- **anchors.csv** lists annotated source spans with dependent checks and the original top-five failures to retrieve each. **traces.csv** records the ordered first dense rank of each source span plus selected source IDs in eight development cases.
- **challenge.csv** and **unresolved.csv** isolate checks where none of the five capped methods returned complete annotated evidence. all_zero means no method retrieved even one annotated span. The URL field is the source pointer as recorded by the mirror. Individual historical links may have moved. The pinned dataset contains the relevant text.
- **manual-probes.csv** contains five illustrative questions authored after inspection of development NDA 610. The listed targets are manual and deliberately excluded from official or training/development metrics.
- The scripts print their summaries when run. See the companion research brief for interpretation.

## Attribution and limits

[ContractNLI](https://stanfordnlp.github.io/contract-nli/) by Yuta Koreeda and Christopher D. Manning, 2021, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See the [paper](https://aclanthology.org/2021.findings-emnlp.164/), source terms and [pinned dataset mirror](https://huggingface.co/datasets/domallen/ContractNLI/tree/c008640dcd0f63434e59d379dde5b3a4d513dea7). These derived results retain identifiers, topics, dispositions and annotations with new window, ranking and diagnostic columns. The archive excludes source contracts and model weights. Model by [BAAI](https://huggingface.co/BAAI/bge-small-en-v1.5). All results are exploratory. No legal assessment or customer behavior was inferred from the similarity scores.
