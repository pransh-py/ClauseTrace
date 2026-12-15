# ClauseTrace | ContractNLI

**Official test** · 123 agreements · 2,091 checks per arm. Each failure stays in the denominator.

| Retrieval | Correct | Accuracy | Macro F1 | Contradiction recall | Complete evidence | Invalid |
|---|---:|---:|---:|---:|---:|---:|
| dense | 1096 | 52.42% | 0.3784 | 4.55% | 74.49% | 0 |
| hybrid | 1088 | 52.03% | 0.3758 | 4.09% | 78.79% | 0 |
| graph | 1088 | 52.03% | 0.3738 | 4.09% | 82.49% | 0 |
| train_majority | 1379 | 65.95% | 0.6168 | 53.64% | — | — |

Complete evidence means every annotated span was retrieved on questions with evidence. The majority reference learns one label per hypothesis from training, with no retrieval or LLM.

Graph minus dense is **−0.38 pp** (paired 95% interval −1.72 to +1.05 pp). 138 wins, 146 losses, 1807 ties. The interval includes zero.

Graph minus hybrid is **+0.00 pp** (paired 95% interval −1.20 to +1.20 pp). 86 wins, 86 losses, 1919 ties. The interval includes zero.

The intervals resample whole agreements in 2,000 paired draws. A win means only the graph got that question right. Ties include both correct and both incorrect.

| Retrieval | API USD / check incl. setup | Mean ms | Median ms | p95 ms | Setup s | Mean ms incl. setup |
|---|---:|---:|---:|---:|---:|---:|
| dense | 0.000000 | 1100.5 | 1084.6 | 1362.1 | 46.01 | 1122.5 |
| hybrid | 0.000000 | 1110.4 | 1092.0 | 1384.8 | 46.09 | 1132.4 |
| graph | 0.000000 | 1140.1 | 1124.0 | 1404.7 | 208.10 | 1239.6 |

Metered API usage only. Local compute, electricity, hardware, hosting and initial model downloads are unpriced. Query times include retrieval, inference and validation. The final column also allocates standalone setup evenly over all checks. Timing varies with hardware and load.

Graph paths added passages on 2,068 checks. Graph and hybrid passed different ordered span lists on 1,033 checks. Adding a graph passage need not change the model answer.

Each arm used the same source candidates, an 800-token source budget, local Qwen3 1.7B 4-bit model, prompt and constrained decoder. The official task measures single-contract inference. The release rehearsal is a separate multi-document workflow.

Run `20261213T161753Z-186a602135d5`  
Manifest `f71a41f3e6f29d6c8f0dd0c8fde8ed79d1f83612b6f3b5ab3e36e0326f7d7ed4`  
Protocol `f60c198c963f51c7ba37d5a6fba338088f907af9b016e324da41fd6f32dd8374`

Run `make eval` for the complete comparison. Run `make report RUN=path/to/run` to recheck the seal and regenerate this report. [Question ledger](questions.csv) · [Machine-readable results](summary.json)
