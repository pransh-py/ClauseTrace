# ContractNLI official test · evidence reader

123 NDAs, 17 statements per agreement and 2,091 decisions per method. Every failure counts as wrong. Scores include all three labels.

| Method | Correct | Accuracy | Macro F1 | Contradiction recall | All evidence retrieved | Correct with a matching citation | Invalid |
|---|---:|---:|---:|---:|---:|---:|---:|
| Vector | 1,688 | 80.73% | 0.7524 | 54.09% | 74.49% | 70.62% | 0 |
| Reranked hybrid | 1,753 | 83.84% | 0.7833 | 59.09% | 91.25% | 78.54% | 0 |
| Graph | 1,759 | 84.12% | 0.7863 | 59.55% | 94.78% | 79.55% | 0 |

The training-majority reference scored 1,379/2,091 (65.95%). The last two evidence metrics cover 1,188 statements with annotated sources. A matching citation requires a correct verdict and at least one cited gold passage. A valid offset alone does not establish support.

## Paired comparisons

- **Graph accuracy versus vector** +3.40 percentage points (95% interval +2.34 to +4.50). 92 gains, 21 losses, 1,978 ties.
- **Graph accuracy versus reranked hybrid** +0.29 percentage points (95% interval +0.10 to +0.53). 7 gains, 1 loss, 2,083 ties.
- **Full evidence versus reranked hybrid (exploratory)** +3.54 percentage points (95% interval +1.98 to +5.17). 57 gains, 15 losses, 1,116 ties.

Intervals use 2,000 paired agreement bootstrap draws, seed 70. The primary comparison measures the whole retrieval pipeline against vector search. Only the hybrid comparison isolates traversal. A zero-crossing interval leaves the effect uncertain.

HydraDB links contributed passages on 1,959 checks, including 925 with passages beyond the initial candidate pool. Disabling those links changed the selected context on 1,353 checks and the label on 8. Graph answers cited a linked span on 107 checks. On 83, the verdict was correct and at least one linked citation matched a gold source.

Average selected passages per question were vector 30.32, reranked hybrid 28.61, graph 28.11. The model sums passage evidence against one null option. Both passage count and wording can affect a prediction. Edges guide retrieval only.

## Per-question measurements

| Method | Mean | Median | p95 | Mean with setup | API cost with setup | Timeouts |
|---|---:|---:|---:|---:|---:|---:|
| Vector | 39.2 ms | 32.5 ms | 59.5 ms | 238.6 ms | $0.000000 | 0 |
| Reranked hybrid | 40.5 ms | 34.3 ms | 60.2 ms | 240.0 ms | $0.000000 | 0 |
| Graph | 42.0 ms | 35.8 ms | 61.0 ms | 360.0 ms | $0.000000 | 0 |

The same frozen Qwen3 1.7B 4-bit encoder and trained decision head read up to 800 BGE source tokens on every method. Shared document encoding and model loading are charged in full to each method. Only graph pays for SelfGraph ingestion and HydraDB readback. Local hardware, energy and hosting are unpriced. The separate training run took 903.7 seconds.

Reproduce with `make eval`. See [the protocol](../../README.md) and [all question timings](questions.csv). This comparison covers fixed single-document claims. It provides no measure of amendment reconciliation.

Run `20261214T221859Z-4c1908d5750c`  
Protocol `fab39d86b34b9278344833b1005e43745d64c43e015be932d782e591ee28f919`  
Checkpoint `8c2d4ca703a325d7c19b50a5514cb77b6cd9165bb6f99d96b56aea4ee3de81a7`
