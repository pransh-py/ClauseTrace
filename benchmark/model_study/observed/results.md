# Does a larger answer model use the extra evidence?

Exploratory ContractNLI development split · 61 agreements × 17 statements. Each cell has 1,037 answers. Every model pair used the same ordered passages and prompt. The registered test results remain separate.

## Primary estimate

A positive interaction means the larger model gained more accuracy with graph retrieval than with vector retrieval. The hybrid comparison isolates the graph expansion step. All changes and intervals below are in percentage points.

| Change in graph advantage from 1.7B to 4B | Net answers | Change | 95% interval |
|---|---:|---:|---:|
| Against dense | +11 | +1.06 | [-0.96, +3.18] |
| Against hybrid | +14 | +1.35 | [-0.96, +3.66] |

## Answer quality

| Qwen3 | Retrieval | Correct | Accuracy | Macro F1 | Contradictions found | Full evidence | Invalid |
|---|---|---:|---:|---:|---:|---:|---:|
| 1.7B | dense | 532 | 51.30% | 0.3730 | 5/95 | 70.52% | 0 |
| 1.7B | hybrid | 545 | 52.56% | 0.3707 | 2/95 | 76.71% | 0 |
| 1.7B | graph | 529 | 51.01% | 0.3549 | 1/95 | 79.15% | 0 |
| 4B | dense | 601 | 57.96% | 0.4113 | 1/95 | 70.52% | 0 |
| 4B | hybrid | 611 | 58.92% | 0.4183 | 1/95 | 76.71% | 0 |
| 4B | graph | 609 | 58.73% | 0.4170 | 1/95 | 79.15% | 0 |

The per-statement training majority scored 706/1037 (68.08%) without reading any contract.

## Paired differences

| Comparison | Change | 95% interval | Wins | Losses | Ties |
|---|---:|---:|---:|---:|---:|
| 1.7B graph minus dense | -0.29 | [-2.22, +1.54] | 78 | 81 | 878 |
| 1.7B graph minus hybrid | -1.54 | [-3.38, +0.29] | 40 | 56 | 941 |
| 4B graph minus dense | +0.77 | [-0.87, +2.22] | 49 | 41 | 947 |
| 4B graph minus hybrid | -0.19 | [-1.35, +0.97] | 23 | 25 | 989 |
| 4B minus 1.7B, dense | +6.65 | [+3.86, +9.45] | 159 | 90 | 788 |
| 4B minus 1.7B, hybrid | +6.36 | [+3.47, +9.45] | 164 | 98 | 775 |
| 4B minus 1.7B, graph | +7.71 | [+4.92, +10.41] | 177 | 97 | 763 |

Intervals use 2,000 paired whole-agreement resamples with seed 70. A tie includes cases where both answers were wrong. Secondary comparisons are descriptive.

## Where the evidence changed

Each body cell shows the number correct. Recovered means the graph method alone returned all annotated spans. Displaced means the control alone returned them all. The group with no annotated spans is separate. The prompts can differ in other ways, so these groups cannot isolate the effect of a particular clause.

| Control | Complete evidence | Questions | 1.7B control | 1.7B graph | 4B control | 4B graph |
|---|---|---:|---:|---:|---:|---:|
| dense | recovered | 69 | 14 | 19 | 26 | 35 |
| dense | displaced | 16 | 6 | 5 | 6 | 5 |
| dense | both | 417 | 123 | 112 | 207 | 204 |
| dense | neither | 112 | 22 | 26 | 33 | 40 |
| dense | unannotated | 423 | 367 | 367 | 329 | 325 |
| hybrid | recovered | 31 | 7 | 5 | 9 | 13 |
| hybrid | displaced | 16 | 3 | 6 | 5 | 5 |
| hybrid | both | 455 | 140 | 126 | 230 | 226 |
| hybrid | neither | 112 | 23 | 25 | 40 | 40 |
| hybrid | unannotated | 423 | 372 | 367 | 327 | 325 |

## Reading and citing

| Qwen3 | Retrieval | Correct with a gold citation / annotated | Wrong despite full evidence / full | NotMentioned predictions |
|---|---|---:|---:|---:|
| 1.7B | dense | 46/614 | 304/433 | 776 |
| 1.7B | hybrid | 40/614 | 328/471 | 775 |
| 1.7B | graph | 42/614 | 355/486 | 776 |
| 4B | dense | 180/614 | 220/433 | 659 |
| 4B | hybrid | 185/614 | 236/471 | 642 |
| 4B | graph | 191/614 | 247/486 | 640 |

A gold citation overlaps at least one annotated span. This check alone cannot establish legal support.

## When the graph found the words but the answer was wrong

This post-hoc diagnostic selects questions labelled as contradictions with every annotated passage present in that method’s context. Each row partitions the full-evidence count by the reader’s output. Supported is particularly important because it reverses the gold reading. Different retrieval methods can have different denominators.

| Model | Retrieval | Full evidence | Contradicted | Supported | Unresolved | Invalid |
|---|---|---:|---:|---:|---:|---:|
| 1.7B | dense | 72 | 4 | 4 | 64 | 0 |
| 1.7B | hybrid | 74 | 2 | 7 | 65 | 0 |
| 1.7B | graph | 79 | 1 | 6 | 72 | 0 |
| 4B | dense | 72 | 1 | 8 | 63 | 0 |
| 4B | hybrid | 74 | 1 | 13 | 60 | 0 |
| 4B | graph | 79 | 1 | 12 | 66 | 0 |

These counts use the sealed local scored rows. They describe disagreement with the dataset and cannot identify why the model chose an answer. The public CSV omits individual labels.

## Cost and latency per question

| Qwen3 | Retrieval | Mean ms | Median ms | p95 ms | Separate setup seconds | API USD with setup |
|---|---|---:|---:|---:|---:|---:|
| 1.7B | dense | 1043.4 | 1047.2 | 1181.8 | 25.0 | 0.000000 |
| 1.7B | hybrid | 1048.9 | 1050.9 | 1182.1 | 25.1 | 0.000000 |
| 1.7B | graph | 1090.8 | 1091.4 | 1239.1 | 147.4 | 0.000000 |
| 4B | dense | 2609.4 | 2607.8 | 2948.2 | 28.9 | 0.000000 |
| 4B | hybrid | 2623.3 | 2622.9 | 2969.2 | 28.9 | 0.000000 |
| 4B | graph | 2666.9 | 2651.9 | 3039.4 | 217.2 | 0.000000 |

Each query includes retrieval, answer generation and validation. Each arm bears its own standalone setup allocation. Local hardware, electricity and hosting are unpriced. The models ran sequentially, so machine load may affect latency differences.

All 3,111 paired prompts passed. Study fingerprint `136b585d0ffb277828fbd4c664ba90b1955f114b44217acfd79bd8e4ef2e395e`.

[Study method](../README.md) · [Per-question pairs](questions.csv) · [Full statistics](comparison.json)
