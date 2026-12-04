# Part 4 · Report, poster and demonstration

| Deliverable | Contents |
| --- | --- |
| [Research report](output/pdf/Project12_Report.pdf) | Six-page paper in the AIAA 4051 NeurIPS-style template, with baseline reproduction, failure taxonomy, method, experiments, resource costs and limitations |
| [Print poster](output/pdf/Project12_Poster.pdf) | 54 × 82 cm portrait poster with the method, matched accuracies, ablations, two reviewed cases and resource costs |
| [Recorded trajectories](TRAJECTORIES.md) | Ten ranks per method, original message excerpts, model answers and judge outputs for analysis and formal test examples |
| [Report source](report_source.tex), [poster source](poster.py) and [builder](build_documents.py) | Editable paper and poster, with tables and plots generated from the archived records |

The poster PDF is the finished print size. Print it at 100% scale and trim the sheet to 54 × 82 cm if needed. It fits both classroom boards. The 56 × 86 cm board leaves 2 cm of total width and 4 cm of total height for positioning.

## Ten-minute poster presentation

| Time | What to cover |
| --- | --- |
| 0–1 min | Use the two same-named phases to explain why content matches can retrieve the wrong memory. State the research question and the ten-message budget. |
| 1–3 min | Introduce GroupMemBench, BM25 and Dense E5. Explain how the baseline review motivated explicit speaker, group and phase matching. |
| 3–5 min | Point to ranks 1–5 and the tail on the poster. Explain scope scoring, the focal topic check and the metadata fallback. |
| 5–7 min | Read the accuracy chart from analysis to formal test. Explain the development ablations and the additional retrieval cost at a similar answer-input length. |
| 7–9 min | Trace the rank-10 recovery and the rank-2 failure. Point out where the supporting message ranked and how the model used it. |
| 9–10 min | Summarize the mixed result and explain how to open the archived evidence, answers and judgments. |

## Demo

Start in the repository root. The replay uses the already archived runs and works with standard Python on a laptop.

```bash
python -B -m part4.demo --case Technology multi_hop_29
python -B -m part4.demo --case Technology user_implicit_16
python -B -m part4.demo --split test --case Finance user_implicit_7
```

1. Show what stays at ranks 1–5. In the first case the selector replaces a status message with `Msg_5831` at rank 10 and recovers the requested QA matrix.
2. Trace the wrong-phase assertion in the second case to `Msg_26706` at rank 7. Explain why a shared channel name gives weaker evidence than the correct phase and topic together.
3. On the formal test case, point to the actual blocker in `Msg_18259` at rank 2. Compare the scope-aware answer with the two baselines to show the difference between retrieving the fact and using it.

For a code walkthrough, start with `prepare()` and `scope_additions()` in the frozen [hybrid retriever](../part3/frozen/hybrid_scope_budget_topic_v57/source/nlp12_part3/hybrid.py). Trace the saved message IDs into the original `retrieved_docs`, then to the answer and judge in the same JSONL row.

## Rebuild the PDFs

Install Python 3.10+, ReportLab and [Tectonic](https://tectonic-typesetting.github.io/), with Tectonic on `PATH`. Copy `neurips_2026_for_aiaa4051.sty` from the course's `AIAA_4051_report.zip` template to `docs/course/`, or pass its path with `--course-style`. The PDFs are ready to use. The builder reads the tables and resource data from the committed archives.

```bash
python -m pip install reportlab
python -B -m part4.build_documents
```

See the [evaluation environment and rerun commands](../docs/REPRODUCIBILITY.md) for generating new model outputs.
