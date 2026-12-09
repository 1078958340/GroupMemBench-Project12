# GroupMemBench · AIAA 4051 Project 12

Speaker- and group-aware memory retrieval for multi-party conversations. This project reproduces BM25 and E5 Dense on GroupMemBench, audits speaker and channel errors, and evaluates a scope-and-topic reranker at a fixed ten-message budget.

**Authors** · HUhaoxiang and Liaojiamin

**Start with the [six-page report](part4/output/pdf/Project12_Report.pdf), [poster](part4/output/pdf/Project12_Poster.pdf), or [three-minute demo](part4/README.md#demo).**

| Part | Contents | Main entry |
| --- | --- | --- |
| 1 · Reproduction | Two content baselines, six question categories and all 768 original answer/judge records | [Part 1](part1/README.md) |
| 2 · Error analysis | One review per saved prediction, seven primary failure categories and source-message examples | [Part 2](part2/README.md) |
| 3 · Retrieval | Frozen scope + topic method, development experiments, matched analysis, formal test and supplementary comparison | [Part 3](part3/README.md) |
| 4 · Report and demo | Course-style report, 116 × 86 cm landscape poster, PDF sources and runnable trajectory replay | [Part 4](part4/README.md) |

## Main results

| Split | BM25 | Dense E5 | Frozen scope + topic |
| --- | ---: | ---: | ---: |
| Matched analysis | 82/256 (32.03%) | 72/256 (28.12%) | **90/256 (35.16%)** |
| Formal test | **13/43 (30.23%)** | 12/43 (27.91%) | 11/43 (25.58%) |

The method was selected on development at 57/128. It improved the analysis comparison and finished two answers behind BM25 on the formal test. The [case review](part3/results/part3_final57_test_20261204_v1/manual_review.md) identifies where supporting evidence was preserved and the answer still failed.

The pre-existing 52/128 scope-query variant scored 12/43 in a [post-hoc test comparison](part3/results/part3_posthoc_scope52_test_20261204_v1/comparison.md).

## Repository layout

| Path | Role |
| --- | --- |
| [data/](data/), [questions/](questions/), [splits/](splits/) | Original two-domain corpus, upstream questions and checksum-pinned question splits |
| [nlp12_local/](nlp12_local/) | Part 1 model adapters, split preparation and baseline runner |
| [nlp12_part3/](nlp12_part3/) | Shared retrieval modules, exploratory methods and evaluation runner |
| [part3/frozen/](part3/frozen/) | Final method snapshot, fixed metrics and original model/corpus fingerprints |
| [baselines/](baselines/), [prompts/](prompts/) | Upstream formatting, prompts and scoring code |
| [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md) | Environment, verified model downloads, rerun commands and result locations |

From the repository root, the default replay uses the saved analysis records and requires only Python.

```bash
python -B -m part4.demo
python -B -m part4.demo --split test
```

## Attribution

GroupMemBench was created by Jingbo Yang, Kwei-Herng Lai, Xiaowen Wang, Shiyu Chang, Yaar Harari, and Evgeniy Gabrilovich. Its source code and prompts are attributed under the [MIT License](docs/licenses/GroupMemBench-MIT.txt). The two domain corpora and original questions are from the [official GroupMemBench release](https://github.com/UCSB-NLP-Chang/GroupMemBench) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The project adds question splits, local model adapters, retrieval methods, and evaluation records.
