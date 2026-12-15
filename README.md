# ClauseTrace

**A deal coordinator has twenty minutes before the next data-room release. Which files should counsel recheck?**

Rehearse adding a closing filing, verify why requests moved and trace the decision to the exact text. The example connects four public Calpine records with five fictional requests. Supporting controls include an unrelated acquisition, a separate disclosure-notice workflow and a local contract claim checker. No file access changes and no notice is sent.

**Start here** · [Plain-English and technical guide](docs/ClauseTrace-explained.docx) · [Judge notebook](notebooks/ClauseTrace_Judges_Tour.ipynb) · [Notebook instructions](notebooks/README.md) · [Privacy and readiness](docs/READINESS.md)

## Bring an NDA and amendments

Run `make local PORT=8047`, then open [My NDA](http://127.0.0.1:8047/agreements). Use public or redacted PDF, DOCX or TXT files. Compare the wording before and after an amendment, search the evidence, check a claim or review a file request. The opt-in local path uses a separate temporary graph per review. See [instructions, limitations and real-document replays](docs/AGREEMENTS.md).

Choose **Find an answer** and ask “How long do we have to destroy copies after a written request?” Check the highlighted words and expand the original and amendment filenames to trace them. Try “As of 2025-03-11, how long did we have to destroy copies?” The date also changes the review. Reset it before the next current question. See [the upload reader and independent first attempts](docs/WEB-READER.md).

To find which earlier requests warrant another look, choose **Review a file request** and **Check and track**. Use **Add amendment** in the same review. Follow the source links under **Tracked requests** to compare wording. If you loaded all the files together, choose **Preview original only** before tracking and **Restore all amendments** afterward. [What the flags mean](docs/AGREEMENTS.md#track-the-impact-on-a-request).

For a dated pass over the 17 fixed ContractNLI statements, use the [local NDA checklist](benchmark/evidence/README.md#try-it-on-public-or-redacted-files). It reconstructs the effective wording from the original and amendments before invoking the same graph engine as the current comparison. The JSON output maps each finding to extracted file offsets. The command declines to issue a verdict if it cannot verify the current wording.

```sh
make evidence-train agreement-deps local-ocr
.runtime/venv/bin/python -m scripts.nda_checklist original.pdf amendment.docx --as-of 2026-10-01 --json
```

## Try the Calpine demo

1. Open **File access review**. Adding the 3 July completion filing moves both Oak requests forward. The bank stays ready on a different branch. **Map** shows which roles the filing reaches. Try **Check a filing** with Guadalupe to see why an unrelated acquisition cannot open this route.
2. Filter the queue by **Missing proof**. Select Riya's request, A03. The filing resolves the date and leaves purpose unverified. **Compare paths** shows the actual before and after. **Preview purpose for A03** adds an assumption for this file only. Other choices remain in effect.
3. Open **Review brief → Prepare counsel note**. Check the exact excerpts and the 2 July share, H05. A past disclosure always stays in manual review. The note covers the whole queue, including filtered-out requests. **Print or save PDF** rechecks the session and evidence before opening the browser's print dialog. Keep any exported copies under your own control.
4. Apply a revision. Preview removal of the closing filing. Add written consent for one file through **Choose requests**. Check which request is still ready on a different basis and which goes back to review. Use **History** to reopen an original citation. **End session** revokes the temporary review across tabs.
5. Try **Claim check → Full NDA terms** with the statement about routine backups. Review the three local readings, open the possible exception and check the original clause. Qualification hints are separate from the text each reader received and may be irrelevant. They never change the model or its score.

The welcome page uses an anonymous preview with no session cookie. The **Benchmark** link opens the methods and, when staged, the verified comparison including losses, uncertainty and latency.

The public demo supports only the named documents. Use fictional information. The public gateway accepts neither customer contracts nor generic HTTP document imports. It has a 15-minute idle limit and a two-hour absolute limit.

## Which model makes the decision?

**Qwen3 1.7B, 4-bit MLX** encodes passages and claims in the fixed checklist. A supervised head scores their evidence. The free-form web claim checker and first ContractNLI comparison use the original generative Qwen reader. It returns a label and can cite a selected passage. **BGE small English v1.5** embeds each statement and passage window. The graph method combines BGE and BM25, then follows SelfGraph relationships in HydraDB. A linked definition or exception must fit the same 800 BGE-token evidence budget. The model files are [pinned by revision and hash](clausetrace/models.lock.json).

The local upload question box uses both verified evidence heads to rank live text, then constrains Qwen to select from those passages. The app can return a short verbatim answer, display the enclosing rule with its qualifications, or decline. The fixed-statement score below does not measure free-form answers on amended documents.

A separate path handles file release. The deal workspace checks recipient role, purpose, prior consent and effective date using scoped rules over sourced relationships. The language model has no authority to release documents. Consider Riya's request. The completion record satisfies the date condition but cannot prove why Riya needs the file.

Two optional diagnostics run outside the live app. The [matched model study](benchmark/model_study/README.md) tests a larger reader on development data. The [local llama.cpp check](docs/LAPTOP.md) runs a single public example with a separately operated Qwen3 8B reader.

## ContractNLI results

The current graph pipeline returned **1,759 correct answers out of 2,091 (84.12%)** on the official test split. Vector search returned **1,688 (80.73%)** with the same frozen Qwen3 1.7B and trained decision head. That is **71 additional correct answers**, or **+3.40 percentage points** from the unrounded counts. The paired 95% agreement-bootstrap interval is +2.34 to +4.50 points. All predictions were valid. The benchmark covers 123 agreements, each with 17 fixed statements.

| Retrieval | Correct | Accuracy | Full evidence | Mean query | Mean with setup | p95 query | Metered API per check |
|---|---:|---:|---:|---:|---:|---:|---:|
| Vector | 1,688 | 80.73% | 74.49% | 39.2 ms | 238.6 ms | 59.5 ms | $0 |
| Reranked hybrid | 1,753 | 83.84% | 91.25% | 40.5 ms | 240.0 ms | 60.2 ms | $0 |
| Graph | 1,759 | 84.12% | 94.78% | 42.0 ms | 360.0 ms | 61.0 ms | $0 |

**What did the graph add?** Lexical retrieval and reranking account for 65 of the 71 net additional answers. Enabling the SelfGraph relationships read back from HydraDB changed eight verdicts relative to reranked hybrid. Seven improved and one got worse. The resulting +0.29-point difference has a paired 95% bootstrap interval of +0.10 to +0.53. This is a small effect based on very few changed verdicts. Among the 1,188 questions with annotated sources, the graph recovered full evidence 57 times and displaced it 15 times. It retrieved all annotated passages on 1,126 checks. A correct verdict with at least one matching citation occurred on 945 checks.

The graph reader recognized 131 of 220 contradictions. It still missed 89. Use it for screening with human review. These figures do not establish accuracy on amendments or arbitrary questions. Training used the 423 training agreements and took 903.7 seconds separately. CPU, GPU, hosting and electricity are unpriced. The same test split was previously evaluated with the original reader. The follow-up protocol was locked before fitting the full checkpoint, with no tuning on individual test records.

[Official results](benchmark/evidence/observed/test/README.md) · [Per-question measurements](benchmark/evidence/observed/test/questions.csv) · [Development results](benchmark/evidence/observed/dev/README.md) · [Reproduction guide](benchmark/evidence/README.md)

## First official comparison

The graph **did not beat vector search on answer accuracy**. The measured graph difference was −0.38 percentage points, with a paired agreement-bootstrap 95% interval from −1.72 to +1.05. The training-majority reference reached 65.95% without reading agreements.

| Retrieval | Accuracy on 2,091 checks | Full evidence on 1,188 annotated checks | Mean time | p95 | Metered API per check |
|---|---:|---:|---:|---:|---:|
| Vector | 52.42% | 74.49% | 1.101 s | 1.362 s | $0 |
| Hybrid | 52.03% | 78.79% | 1.110 s | 1.385 s | $0 |
| Graph | 52.03% | 82.49% | 1.140 s | 1.405 s | $0 |

The graph arm identified 9 of 220 contradictions. The held-out result is a reason to require human review. Local power, hardware and hosting are outside the metered cost. The [published run](benchmark/official/README.md) and [per-question measurements](benchmark/official/questions.csv) include the losing comparisons and setup overhead. Those numbers refer to the first sealed run. Machine timings will vary.

## What happened with a larger reader?

On all 1,037 **development** questions, the 4B graph reader rose from 51.01% to 58.73% correct compared with 1.7B. At 4B, vector scored 57.96% and hybrid 58.92%. The gain specific to graph over vector was +1.06 points, with an interval from −0.96 to +3.18. The larger reader helped every method. Graph reading still missed 94 of 95 contradictions. Mean graph query time rose from 1.09 to 2.67 seconds. The simpler training-majority reference scored 68.08%.

The [development comparison](benchmark/model_study/observed/results.md) includes every control, both readers and the recovered and displaced evidence. These runs have different agreement sets from the official test. No test retraining or replacement of the live reader was made.

## Run it locally

Validated target is Apple Silicon with Python 3.13, Docker Compose v2, curl, make, a running Docker engine and network access for the pinned downloads. Use a working directory without spaces or set `CT_HOME` to a new absolute path without spaces. Make downloads about 1 GiB of model files plus the graph image and Python dependencies. Serving the app also fetches a pinned public NDA template. No paid model API key is needed.

```sh
make test
make start
```

Open [localhost on port 8031](http://127.0.0.1:8031/). Stop the application with Ctrl-C, then `make stop`. The local graph is on loopback port 17687. The official runner uses a separate Docker project, token and volume on port 17688. The demo gateway uses port 17689 for a third graph. Avoid concurrent runs of the same project.

## Reproduce the comparison

```sh
make eval RUN=benchmark/results/official-01
make evidence-replay RUN=benchmark/results/official-01
```

Plain `make eval` selects a fresh timestamped directory. The first invocation verifies model files, fits the shared reader and ranker on the training split and runs the official test. It writes every prediction before opening gold for scoring. `make evidence-dev` runs development. The [current protocol and reproduction guide](benchmark/evidence/README.md) describe the data, isolated graph, cost allocation and limitations. Use `make evidence-verify` with the published ledgers to check both receipts and recompute the paired differences.

Open `inspect-local.html` in your run directory to trace every question through the selected passages, offsets, graph relationships and citations. The file contains full contract text and labels. Keep it local. The `public/` folder contains the export without document text or gold labels.

The original protocol remains available through `make eval-original`. It includes the public deal workflow and notebook trace. `make smoke` and `make dev DOCS=2` exercise that original generative reader on short runs.

### Check the math without generating answers

For the first comparison, from the source archive with the published ledger, run `make judge` in an environment with Jupyter, nbconvert and a Python 3 kernel. The [offline tour](notebooks/README.md) also has a standard-library option. It recalculates the published measurements from the exported flags and checks a real trace. Reading raw gold labels and generating new answers requires the separate benchmark.

## What is built

| Area | Implementation |
|---|---|
| Public deal | [SelfGraph insertions, evidence offsets and HydraDB traversal](clausetrace/exhibits.py), [scoped review rules](clausetrace/review.py), [counsel note](clausetrace/handoff.py), [session API](clausetrace/web.py) and a browser UI. |
| Inference | [Shared engine](clausetrace/engine.py), [automatic text extraction](clausetrace/graph.py), [three retrieval arms](clausetrace/retrieval.py), [local classifier](clausetrace/answer.py). |
| Evidence | [Workflow integration audit](scripts/workflow.py), [replay-verified report](scripts/report.py) and [browser checks](tests/browser.cjs) and [complete handoff exercise](tests/product.cjs). |
| Operations | [Deployment and testing](docs/RUNBOOK.md), [commercial pilot](docs/PILOT.md), [architecture board](docs/architecture/ClauseTrace.excalidraw) and [private review boundaries](docs/adr/0002-session-only-review.md). |

The application uses typed, scoped rules for the public deal. The claim checker and offline evaluation share the general retrieval and answer path. SelfGraph uses a local extractor with a deterministic grammar. Nothing here claims autonomous contract interpretation, a verified private deployment or a production access-control integration.

[License for original code](LICENSE) · [Upstream rights, model and document sources](NOTICE.md)
