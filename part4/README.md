# Part 4 · Report, poster and demonstration

| Deliverable | Contents |
| --- | --- |
| [Research report](output/pdf/Project12_Report.pdf) | Six-page paper in the AIAA 4051 NeurIPS-style template, with message-level error analysis, method, matched results, efficiency choices and case review |
| [Print poster](output/pdf/Project12_Poster.pdf) | 56 × 86 cm portrait poster with the selection pipeline, development ablations, six-type results, evidence and cost, and two case replays |
| [Recorded trajectories](TRAJECTORIES.md) | Ten ranks per method, original message excerpts, model answers and judge outputs for analysis and formal test examples |
| [Report source](report_source.tex), [poster source](poster.py) and [builder](build_documents.py) | Editable paper and poster, with tables and plots generated from the archived records |

Print the poster at 100% scale and trim to the 56 × 86 cm portrait page size for the smaller classroom board.

## Ten-minute poster presentation

| Time | What to cover |
| --- | --- |
| 0–1 min | Use the two same-named phases to explain why content matches can retrieve the wrong memory. State the research question and the ten-message budget. |
| 1–3 min | Use the project overview to introduce GroupMemBench and the three splits. Point to the baseline error chart and the reply example that motivated speaker-aware selection. |
| 3–5 min | Use the rank diagram and the three-step flow to explain the anchors, scope score, focal topic check and fallback. Show where the event-focused query helped temporal questions and why the overall development result favored v57. |
| 5–7 min | Compare the overall bars, then use the six-type table to trace the analysis gains. Use the evidence and cost tables to explain the support subset and the latency trade-off. |
| 7–9 min | Ask the audience which message they would put at rank 10. Open the first replay and reveal the original answer. Then trace the failure with support still at rank 2. |
| 9–10 min | Summarize the paired outcomes and take questions. Use the archived ranks and judgments to answer a question about an individual result. |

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

Install Python 3.10+, ReportLab and [Tectonic](https://tectonic-typesetting.github.io/), with Tectonic on `PATH`. The [bundled LaTeX style](report_style/neurips_2026_for_aiaa4051.sty) comes from the course's `AIAA_4051_report.zip` and retains the original NeurIPS style credits. The builder reads the tables and resource data from the committed archives. To use a different copy of the style, pass its path with `--course-style`.

```bash
python -m pip install reportlab
python -B -m part4.build_documents
```

See the [evaluation environment and rerun commands](../docs/REPRODUCIBILITY.md) for generating new model outputs.
