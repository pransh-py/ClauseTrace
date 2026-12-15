# ClauseTrace notebook guide

Open [ClauseTrace_Judges_Tour.ipynb](ClauseTrace_Judges_Tour.ipynb) for the executable tour of the registered ContractNLI comparison. It includes saved outputs and runs offline using Python's standard library. No MLX, graph service, network, inference or third-party analysis package is needed by the cells.

A separate [public filing example](public-review.json) shows why the closing affects purchasers and why two files belonging to the same recipient diverge when the filing is withdrawn. The notebook checks the excerpt hashes and offsets, follows three incoming edges, then verifies the alternative consent and historical review. The file contains public SEC excerpts from the same application fixture and fictional IDs. To reconstruct it with the actual ledger, run `make review-trace RUN=benchmark/results/new-public-trace` in an isolated environment. The new directory contains a fresh public-review.json. No changes are made to the published snapshot.

The tour verifies the six published report payloads, their run-identity links and the registered source fingerprint. It requires all 6,273 terminal rows, independently recalculates accuracy, annotated evidence coverage, paired differences, 2,000 agreement-bootstrap draws, query latency and exported metered-cost arithmetic, and rejects an altered correctness flag, a missing row and a duplicate row. One genuine numeric retrieval trace is shown without NDA text.

The tour also verifies a separate development export with 3,111 reader pairs. It checks the exported observations for 61 agreements and 17 statements, reproduces the per-size accuracies, mean question latencies, setup-inclusive metered charges and paired bootstrap interaction estimates. These sections use two separate denominators. Each official test method has 2,091 questions. Each development method has 1,037.

## Execute

Keep `notebooks/`, `benchmark/model_study/observed/`, `benchmark/official/`, `benchmark/protocol.lock.json` and the registered source files together in the extracted repository. Open the notebook in a Python 3 Jupyter environment and select **Restart Kernel and Run All**. The notebook locates the repository by walking upward from the working directory.

With Jupyter and its Python kernel already installed, execute into a separate output location from the repository root:

```sh
mkdir -p .local/notebook
jupyter nbconvert --to notebook --execute notebooks/ClauseTrace_Judges_Tour.ipynb \
  --output ClauseTrace_Judges_Tour.executed.ipynb --output-dir .local/notebook
```

The cells can also be checked without Jupyter or notebook packages:

```sh
python3 - <<'PY'
import json
from pathlib import Path

path = Path("notebooks/ClauseTrace_Judges_Tour.ipynb")
notebook = json.loads(path.read_text(encoding="utf-8"))
scope = {"__name__": "__main__"}
for index, cell in enumerate(notebook["cells"]):
    if cell["cell_type"] == "code":
        source = cell["source"]
        if isinstance(source, list):
            source = "".join(source)
        exec(compile(source, f"<notebook-cell-{index}>", "exec"), scope)
PY
```

The notebook's code writes no files. Its final cell checks that every allowlisted original public artifact and registered source file has the same byte hash as at entry. It never loads a gold-label file, private NDA text, raw prediction file, runtime directory or running development study.

## Evidence boundaries

The public ledger contains exported correctness and evidence-completeness flags, not predicted or gold classes. This notebook independently verifies their arithmetic; it does not independently rejudge answer correctness. It cannot recalculate macro-F1, contradiction recall or the training-majority baseline, or reconstruct raw citation semantics, setup seconds or attempt-level billing from the CSV. Reported setup seconds and majority accuracy are labelled as copied context.

The integrity pins identify one reviewed export, not an external signature. A checksum mismatch must stop execution; do not bypass it or silently substitute another run. The negative controls alter only in-memory copies. Original labels are neither opened nor modified; their hidden contents cannot be independently attested by this public-only tour.

The conclusion applies to the registered local Qwen3 1.7B reader: graph retrieval covered more annotated evidence without demonstrating higher answer accuracy. It is separate from the Calpine rehearsal, live Common Paper and Calpine claim checks, and the separate development study.

## Fresh evaluation

The notebook does not invoke these commands. A fresh model evaluation requires the pinned application setup, dataset access, local model weights and Docker described in [RUNBOOK.md](../docs/RUNBOOK.md):

```sh
make test
make eval WITH_MODEL_STUDY=0 RUN=benchmark/results/judge-fresh-run
make replay RUN=benchmark/results/judge-fresh-run
make report RUN=benchmark/results/judge-fresh-run
```

Choose a new run directory. `make eval` checks the frozen protocol, executes and seals the full test comparison, and also produces the local inspector, separate workflow audit and post-hoc diagnostics. `WITH_MODEL_STUDY=0` keeps the optional model study out of this reproduction. Fresh inference results and timings may vary; saved-run arithmetic must replay exactly. Keep the published notebook anchored to its original export until a new identity pin is separately reviewed.
