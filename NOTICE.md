# Source and software notices

The MIT grant in LICENSE covers original ClauseTrace software and documentation. Upstream components, public excerpts, fonts, icons, model weights and research datasets retain their own terms. The package does not redistribute a database image, an NDA corpus or model weights.

| Component | Provenance |
|---|---|
| HydraDB 0.5.0 | [Source](https://github.com/hydra-db/hydradb) and [Elastic License 2.0](https://github.com/hydra-db/hydradb/blob/main/LICENSE). The app offers specific deal-review operations. It exposes no arbitrary database client or query interface. |
| SelfGraph 0.3.0 | [Source and Apache 2.0 license](https://github.com/hydra-db/selfgraph/blob/main/LICENSE). The application supplies local extractors and uses HydraDBStore. |
| ContractNLI | Yuta Koreeda and Christopher D. Manning, [ContractNLI, Findings of EMNLP 2021](https://aclanthology.org/2021.findings-emnlp.164/). [Original project](https://stanfordnlp.github.io/contract-nli/) and [pinned mirror](https://huggingface.co/datasets/domallen/ContractNLI/tree/c008640dcd0f63434e59d379dde5b3a4d513dea7). The [dataset license](https://stanfordnlp.github.io/contract-nli/#license) is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Derived annotations in the research tables retain this attribution. Our scripts select cases, group evidence and calculate ranks. The full contract dataset is downloaded separately. |
| Models | [BGE small English v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5) and [Qwen3 1.7B 4-bit MLX](https://huggingface.co/mlx-community/Qwen3-1.7B-4bit). Repository revisions and file hashes are pinned in the engine. |
| Typography and symbols | Fontsource Latin [Funnel Display](clausetrace/static/funnel-display-license.txt), [Funnel Sans](clausetrace/static/funnel-sans-license.txt) and [DM Mono](clausetrace/static/dm-mono-license.txt) under OFL. [Lucide license](clausetrace/static/lucide-license.txt) accompanies the SVG sprite. |
| Layout and motion | Selected CSS and JavaScript runtime files in [kit](clausetrace/static/kit) from design-taste-frontend, copyright 2026 Leonxlnx, distributed under the [MIT license](clausetrace/static/taste-license.txt). |

## Public documents

The product shows selected quotations. The separate full-terms option downloads [Common Paper Mutual NDA v1.0 Standard Terms](https://github.com/CommonPaper/Mutual-NDA/blob/2a3068b6c0ab6015c440f541d5b215bc3ac2f4cb/Mutual-NDA.md) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Markdown emphasis, HTML styling and blank lines are removed and the numbered clauses are segmented for search. Party-specific cover pages are excluded. Both the attribution and original line numbers accompany the in-app viewer. Offsets are relative to the selected text, preserving code points and using an exclusive end. Each source has an original link. Dates in the UI identify the named agreement or event, which can precede the filing date. The scenario requests and evidence assumptions are fictional.

- Calpine [confidentiality agreement](https://www.sec.gov/Archives/edgar/data/916457/000091645714000028/exhibit104-confidentiality.htm), [amendment](https://www.sec.gov/Archives/edgar/data/916457/000091645714000028/exhibit105-amendmenttoconf.htm), [sale contract](https://www.sec.gov/Archives/edgar/data/916457/000091645714000028/exhibit101-purchaseandsale.htm) and [completion report](https://www.sec.gov/Archives/edgar/data/916457/000091645714000028/cpn_8kxjulyx7x2014xclosing.htm).
- Calpine [Guadalupe acquisition](https://www.sec.gov/Archives/edgar/data/916457/000091645714000016/R8.htm) for a different transaction involving the same issuer.
- [Nimble and HPE confidentiality agreement](https://www.sec.gov/Archives/edgar/data/1452751/000119312517086167/d334994dex99e3.htm) for the separate notice scenario.

The decision logic is an engineering demonstration with a limited document set. Have qualified counsel check the full record. Never upload confidential data or treat a model label as permission to release material.
