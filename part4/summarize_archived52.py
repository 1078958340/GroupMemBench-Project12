"""Verify the supplemental 52-version test against the frozen formal comparison."""

import argparse
import json
from pathlib import Path

from baselines.rag_common.eval_lib import format_retrieved_message, load_conversation_messages
from nlp12_local.prepare_splits import DOMAINS, QTYPES, ROOT, read_jsonl
from part3.summarize import read_run
from part3.summarize_final_analysis import FINAL, METHODS, load_results

ARCHIVED = "hybrid_scope_query"
CONFIG_KEYS = (
    "domain", "split", "selected_question_ids", "top_k", "qa_batch_size", "seed", "retrieval_only",
    "retrieval", "reused_runs", "split_manifest_sha256", "conversation_sha256", "upstream", "sources",
)
MODEL_KEYS = ("qwen_config_sha256", "e5_config_sha256", "generation", "embedding", "versions")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def verify(extra, formal, formal_rows):
    if (extra / "frozen_sources.sha256").read_bytes() != (formal / "frozen_sources.sha256").read_bytes():
        raise ValueError("The archived method must use the same frozen source archive")
    for domain in DOMAINS:
        archive = extra / "arms" / ARCHIVED / domain
        observed = read_json(archive / "run_config.json")
        expected = read_json(formal / "arms/bm25" / domain / "run_config.json")
        for name in CONFIG_KEYS:
            if observed[name] != expected[name]:
                raise ValueError(f"Mismatching setting {name} at {domain}")
        for name in MODEL_KEYS:
            if observed["models"][name] != expected["models"][name]:
                raise ValueError(f"Mismatching model setting {name} at {domain}")
        corpus = ROOT / "data/final" / domain / f"synthetic_domain_channels_rolevariants_{domain}.json"
        original = {msg["msg_node"]: format_retrieved_message(msg) for msg in load_conversation_messages(str(corpus))}
        for qtype in QTYPES:
            if not expected["selected_question_ids"].get(qtype):
                continue
            for row in read_jsonl(archive / f"{ARCHIVED}__{qtype}.jsonl"):
                key = domain, qtype, row["question_id"]
                baseline = formal_rows[key]["bm25"]["retrieved_message_ids"]
                selected = row["retrieved_message_ids"]
                if (row["retrieval"]["baseline_message_ids"] != baseline or selected[:6] != baseline[:6]
                        or len(set(selected) - set(baseline)) > 2):
                    raise ValueError(f"The 52-version protection or replacement policy differs at {key}")
                if row["retrieved_docs"] != [original[mid] for mid in selected]:
                    raise ValueError(f"The archived method received a modified passage at {key}")


def summarize(extra, formal):
    formal_rows, verdicts, _ = load_results(formal, "test")
    side = read_run(extra / "arms" / ARCHIVED, "test")
    if tuple(side) != (ARCHIVED,) or side[ARCHIVED].keys() != formal_rows.keys():
        raise ValueError("The supplemental comparison must use exactly the same 43 test questions")
    verify(extra, formal, formal_rows)
    verdicts.update(side)
    methods = (*METHODS, ARCHIVED)
    counts = {}
    for kind in (*QTYPES, "overall"):
        keys = [key for key in formal_rows if kind in (key[1], "overall")]
        counts[kind] = {method: [sum(verdicts[method][key] for key in keys), len(keys)] for method in methods}
    ancillary = verdicts[ARCHIVED]
    pairs = {}
    for method in METHODS:
        other = verdicts[method]
        pairs[method] = {
            "gains": sum(ancillary[key] and not other[key] for key in formal_rows),
            "losses": sum(other[key] and not ancillary[key] for key in formal_rows),
        }
    return {"counts": counts, "archived52_vs": pairs}


def render(result):
    methods = (*METHODS, ARCHIVED)
    display = ("BM25", "Dense", "Frozen 57", "Archived 52")
    lines = [
        "# Post-hoc comparison of the previously developed 52 version", "",
        "The 52/128 variant was evaluated after the frozen formal results were known. The formal comparison "
        "continues to identify Scope + topic as the preselected method.", "",
        "| Question type | " + " | ".join(display) + " |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for kind, row in result["counts"].items():
        values = [row[method] for method in methods]
        text = [f"{n}/{total} ({n / total:.2%})" if total else "-" for n, total in values]
        lines.append(f"| {kind} | " + " | ".join(text) + " |")
    lines += ["", "| Archived 52 vs. | Wrong to correct | Correct to wrong |", "| --- | ---: | ---: |"]
    for method, label in zip(METHODS, display[:3], strict=True):
        entry = result["archived52_vs"][method]
        lines.append(f"| {label} | {entry['gains']} | {entry['losses']} |")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("extra", type=Path)
    parser.add_argument("formal", type=Path)
    args = parser.parse_args()
    result = summarize(args.extra, args.formal)
    report = render(result)
    (args.extra / "comparison.md").write_text(report, encoding="utf-8")
    (args.extra / "paired_summary.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(report, end="")


if __name__ == "__main__":
    main()
