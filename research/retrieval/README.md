# Exploratory retrieval replay

This folder reproduces the ContractNLI development-set retrieval analysis and NLI4CT input-length check in the research brief. It contains no submission, answer model, live database or accuracy benchmark. The two CSV files in this folder are the measured development rankings. Keep a copy before rerunning if you want to compare them. No API keys are needed.

## Reproduce

Use Python 3.13 and curl. Run these commands from the research directory. The first download is roughly 140 MB. The tested setup used macOS on Apple Silicon and the CPU execution provider.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python inputs.py
.venv/bin/python analyze.py
.venv/bin/python summary.py
```

Skip analyze.py to summarize the two saved CSV files. Each row corresponds to a development question with annotated evidence. The 423 unmentioned checks have no annotated evidence and are omitted only from these rankings. IDs under gold use zero-based source span indices. Ranks are one-based. The first and last columns hold the first rank with any evidence and the first rank where every gold span is present. Window ranges are inclusive. The tokens3 and tokens5 fields count BGE tokens over deduplicated source spans. Tiny numerical differences between platforms can change close rankings.

## Sources

- [ContractNLI](https://stanfordnlp.github.io/contract-nli/) by Yuta Koreeda and Christopher D. Manning, 2021, published under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Verify the project terms. The [development data mirror](https://huggingface.co/datasets/domallen/ContractNLI) is pinned by revision and hash. Derived CSVs retain topic labels and span IDs, adding ranks.
- [BGE-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5), BAAI. The script uses the model's ONNX file and tokenizer.
- [NLI4CT](https://github.com/ai-systems/nli4ct) from the SemEval 2023 Task 7 organizers. Only descriptive metadata and lengths are computed. The clinical test answers do not enter either retrieval method.

The archive excludes model weights, source datasets and environments. Review upstream terms before downloading. No ContractNLI test data is downloaded.
