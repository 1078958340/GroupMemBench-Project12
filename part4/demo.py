"""Replay archived retrieval and answer traces without a GPU."""

import argparse
import sys
from textwrap import shorten

from .records import ARCHIVES, DOMAINS, METHOD_LABELS, METHODS, question_rows

SHOWCASE = {
    "analysis": {
        ("Finance", "term_ambiguity_21"): ("Msg_11237", "Msg_26460"),
        ("Technology", "multi_hop_29"): ("Msg_5831", "Msg_24579"),
        ("Technology", "user_implicit_16"): ("Msg_16640", "Msg_26706", "Msg_21855"),
    },
    "test": {
        ("Finance", "user_implicit_7"): ("Msg_18259", "Msg_4967", "Msg_5077"),
    },
}


def cell(text):
    return " ".join(str(text).split()).replace("|", "\\|")


def trajectory(archive, domain, question_id, examples):
    rows = question_rows(archive, domain, question_id)
    baseline, _, final = (rows[method] for method in METHODS)
    ids = [rows[method]["retrieved_message_ids"] for method in METHODS]
    old, _, new = ids
    scope = final["retrieval"]["scope"]
    clues = [f"{key} `{cell(scope[key])}`" for key in ("phase", "groups", "speakers") if scope[key]]
    added = [mid for mid in new if mid not in old]
    removed = [mid for mid in old if mid not in new]
    if final["retrieval"]["baseline_message_ids"] != old or old[:5] != new[:5]:
        raise ValueError("The frozen anchor policy differs from the archived evidence")

    lines = [f"## {domain} / `{question_id}`", "", baseline["query"], "",
             f"Scope recognized from the question: {', '.join(clues) or 'no recognized scope'}.",
             "The ordered BM25 top five are shared with Scope + topic.",
             f"Tail additions: {', '.join(added) or 'none'}. Tail removals: {', '.join(removed) or 'none'}.",
             "", "| Rank | " + " | ".join(METHOD_LABELS) + " |", "| ---: | --- | --- | --- |"]
    for rank, column in enumerate(zip(*ids, strict=True), 1):
        lines.append(f"| {rank} | " + " | ".join(f"`{mid}`" for mid in column) + " |")

    snippet_by_id = {}
    for row in rows.values():
        snippet_by_id.update(zip(row["retrieved_message_ids"], row["retrieved_docs"], strict=True))
    excerpts = [mid for mid in examples if mid in snippet_by_id] or added or new[:1]
    lines += ["", "### Original evidence excerpts", ""]
    for mid in excerpts:
        header, _, body = snippet_by_id[mid].partition("\n")
        text = shorten(" ".join(body.split()), width=400, placeholder=" ...")
        lines += [f"`{mid}` {header}", "", "> " + text, ""]
    lines += ["### Recorded answers", "", f"Reference: {cell(baseline['reference_answer'])}", "",
              "| Method | Answer | Judge |", "| --- | --- | --- |"]
    for method, label in zip(METHODS, METHOD_LABELS, strict=True):
        row = rows[method]
        lines.append(f"| {label} | {cell(row['agent_answer'])} | {cell(row['judge_answer'])} |")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=ARCHIVES, default="analysis")
    parser.add_argument("--case", nargs=2, metavar=("DOMAIN", "QUESTION_ID"))
    args = parser.parse_args()
    if args.case and args.case[0] not in DOMAINS:
        parser.error("Choose Finance or Technology.")
    examples = SHOWCASE[args.split]
    cases = [tuple(args.case)] if args.case else examples
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(f"# GroupMemBench retrieval demonstration ({args.split})\n")
    for domain, question_id in cases:
        print(trajectory(ARCHIVES[args.split], domain, question_id, examples.get((domain, question_id), ())))
        print()


if __name__ == "__main__":
    main()
