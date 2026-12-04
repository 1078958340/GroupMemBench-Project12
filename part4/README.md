# Part 4 · Report, poster and demonstration

| Deliverable | Contents |
| --- | --- |
| [Research report](output/pdf/Project12_Report.pdf) | Six pages on the research question, baseline reproduction, failure taxonomy, retrieval method, experiments, efficiency, limitations and conclusions |
| [Poster](output/pdf/Project12_Poster.pdf) | A1 landscape summary with an accuracy chart, development ablations and paired evidence cases |
| [Recorded trajectories](TRAJECTORIES.md) | Ten ranks per method, original message excerpts, model answers and judge outputs for analysis and formal test examples |
| [Report source](report_source.md) and [builder](build_documents.py) | Editable narrative and figures generated from the submitted run summaries |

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

Install ReportLab and run the builder from the repository root. It reads the tables and resource data from the committed archives.

```bash
python -m pip install reportlab
python -B -m part4.build_documents
```

See the [evaluation environment and rerun commands](../docs/REPRODUCIBILITY.md) for generating new model outputs.
