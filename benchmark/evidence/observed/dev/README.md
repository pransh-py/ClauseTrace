# ContractNLI development · evidence reader

61 NDAs, 17 statements per agreement and 1,037 decisions per method. Every failure counts as wrong. Scores include all three labels.

| Method | Correct | Accuracy | Macro F1 | Contradiction recall | All evidence retrieved | Correct with a matching citation | Invalid |
|---|---:|---:|---:|---:|---:|---:|---:|
| Vector | 828 | 79.85% | 0.7327 | 54.74% | 70.52% | 68.89% | 0 |
| Reranked hybrid | 854 | 82.35% | 0.7578 | 61.05% | 90.72% | 77.04% | 0 |
| Graph | 857 | 82.64% | 0.7585 | 61.05% | 94.30% | 77.85% | 0 |

The training-majority reference scored 706/1,037 (68.08%). The last two evidence metrics cover 614 statements with annotated sources. A matching citation requires a correct verdict and at least one cited gold passage. A valid offset alone does not establish support.

## Paired comparisons

- **Graph accuracy versus vector** +2.80 percentage points (95% interval +1.16 to +4.73). 49 gains, 20 losses, 968 ties.
- **Graph accuracy versus reranked hybrid** +0.29 percentage points (95% interval -0.10 to +0.77). 5 gains, 2 losses, 1,030 ties. The interval includes zero.
- **Full evidence versus reranked hybrid (exploratory)** +3.58 percentage points (95% interval +1.48 to +6.01). 31 gains, 9 losses, 574 ties.

Intervals use 2,000 paired agreement bootstrap draws, seed 70. The primary comparison measures the whole retrieval pipeline against vector search. Only the hybrid comparison isolates traversal. A zero-crossing interval leaves the effect uncertain.

HydraDB links contributed passages on 983 checks, including 558 with passages beyond the initial candidate pool. Disabling those links changed the selected context on 732 checks and the label on 8. Graph answers cited a linked span on 51 checks. On 40, the verdict was correct and at least one linked citation matched a gold source.

Average selected passages per question were vector 26.78, reranked hybrid 25.07, graph 24.62. The model sums passage evidence against one null option. Both passage count and wording can affect a prediction. Edges guide retrieval only.

## Per-question measurements

| Method | Mean | Median | p95 | Mean with setup | API cost with setup | Timeouts |
|---|---:|---:|---:|---:|---:|---:|
| Vector | 36.3 ms | 30.6 ms | 51.9 ms | 251.0 ms | $0.000000 | 0 |
| Reranked hybrid | 37.8 ms | 32.6 ms | 52.7 ms | 252.5 ms | $0.000000 | 0 |
| Graph | 39.7 ms | 34.2 ms | 55.5 ms | 330.1 ms | $0.000000 | 0 |

The same frozen Qwen3 1.7B 4-bit encoder and trained decision head read up to 800 BGE source tokens on every method. Shared document encoding and model loading are charged in full to each method. Only graph pays for SelfGraph ingestion and HydraDB readback. Local hardware, energy and hosting are unpriced. The separate training run took 903.7 seconds.

Reproduce with `make evidence-dev`. See [the protocol](../../README.md) and [all question timings](questions.csv). This comparison covers fixed single-document claims. It provides no measure of amendment reconciliation.

Run `20261214T221034Z-6c0bbf6337f9`  
Protocol `fab39d86b34b9278344833b1005e43745d64c43e015be932d782e591ee28f919`  
Checkpoint `8c2d4ca703a325d7c19b50a5514cb77b6cd9165bb6f99d96b56aea4ee3de81a7`
