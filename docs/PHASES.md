# ClauseTrace build plan

The first release is a working deal review and a reproducible experiment. A private deployment is separate because it requires controlled infrastructure and verified disposal.

| Phase | Milestone | Acceptance |
|---|---|---|
| 1 | Pinned local stack | Real SelfGraph text ingestion, a HydraDB relationship surviving restart and an exact citation. |
| 2 | Shared evidence engine | Same segmentation, embedding budget, LLM and citation validation for dense, hybrid and graph. |
| 3 | Release rehearsal | Four exhibits, role and date branches, scoped consent, historical warnings, reversible comparisons and explicit session expiry. |
| 4 | Public application | Enter new requests in a working mobile and desktop interface. Follow sources and reset without altering another visitor’s data. |
| 5 | Reproduction | Run training smoke checks, freeze the experiment, execute the official comparison once and verify reports from recorded attempts. |
| 6 | Submission | Deployment checks, release package, source attribution, social launch recording and a human-presented technical walkthrough. |
| 7 | Private pilot | Follow [the private workspace decision](adr/0002-session-only-review.md). Keep confidential uploads disabled until isolation and disposal are demonstrated in a customer-controlled environment. |

The official success criterion is higher classification accuracy than matched dense retrieval on all 2,091 official checks. Publish the strong hybrid comparison and all costs and latencies even where the graph loses.

## Implementation status

- Phases 1 and 2 have working code, isolated tests, a restart check and a cold training rehearsal.
- Phases 3 and 4 have a public review workspace with six-width navigation coverage and two-width live model checks. The isolated fixture audit covered 4,096 directed evidence comparisons and 20,480 request checks against full recomputation. It missed zero changes. There were 2,560 unchanged requests among those rechecked. See `make workflow` and [verification](VERIFICATION.md).
- Phase 5 uses the frozen replacement run documented in [verification](VERIFICATION.md). The sealed result missed the accuracy target. Graph retrieval scored 52.03% against 52.42% for vector retrieval. Full evidence coverage rose from 74.49% to 82.49%. Read `benchmark/official/README.md` in an archive with the verified results. A source-only package has no official report.
- Phase 6 includes the public preview, a launch cut, a local camera and microphone recorder, and a source archive. The technical submission requires a human-presented recording. A tunnel and an archive alone cannot establish permanent hosting or public repository publication.
- Phase 7 has passed a [synthetic isolation check](PRIVATE-LAB.md). This is partial coverage. Real confidential reviews remain disabled.

## Local V1 review, 14 December

The [four-page guide](ClauseTrace-explained.docx) separates the file-review rules from model inference. The desk supports local search, per-request proof previews and a session-checked counsel note with exact public excerpts. The claim checker surfaces possible qualifications independently of each model's reading. State changes, archived paths, identity checks, disposal and synthetic crash observations are covered by the [readiness assessment](READINESS.md). The public gateway excludes uploads. [Local agreement review](AGREEMENTS.md) accepts public or redacted files in an isolated loopback process. Confidential deployment remains unverified. The [judge notebook](../notebooks/README.md) runs the published calculation checks without weights or a service. The [larger-reader experiment](../benchmark/model_study/README.md) is a development diagnostic. No experimental branch can replace the original test result. The [optional laptop reader](LAPTOP.md) is separate from the web application.

Public delivery, additional launch work and submission are paused at the owner's request. The recorded official comparison remains below the challenge's accuracy threshold.
