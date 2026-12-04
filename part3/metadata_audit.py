"""Measure scope alignment and inspect the previously labeled analysis failure subset."""

import argparse
import csv
import json
from pathlib import Path

from baselines.rag_common.eval_lib import load_conversation_messages
from nlp12_local.prepare_splits import DOMAINS, ROOT

from .summarize_final_analysis import FINAL, LABELS, METHODS, load_results


def metadata():
    output = {}
    for domain in DOMAINS:
        corpus = ROOT / "data/final" / domain / f"synthetic_domain_channels_rolevariants_{domain}.json"
        output[domain] = {message["msg_node"]: message for message in load_conversation_messages(str(corpus))}
    return output


def alignment(rows, messages, scope_key, raw_key):
    eligible = {key: pair[FINAL]["retrieval"]["scope"][scope_key][0]
                for key, pair in rows.items() if len(pair[FINAL]["retrieval"]["scope"][scope_key]) == 1}
    by_method = {}
    for method in METHODS:
        hits = []
        for key, target in eligible.items():
            ids = rows[key][method]["retrieved_message_ids"]
            values = [messages[key[0]][mid].get(raw_key, "") for mid in ids]
            if raw_key == "author":
                values = [value.casefold() for value in values]
            hits.append(sum(value == target for value in values))
        by_method[method] = {"matching_slots": sum(hits), "questions_with_a_match": sum(n > 0 for n in hits)}
    return {"questions": len(eligible), "slots": 10 * len(eligible), "methods": by_method}


def historical_failures(rows, verdicts):
    path = ROOT / "part2/Part2_Final_Reviewed_Answers.csv"
    with path.open(encoding="utf-8-sig", newline="") as stream:
        cases = {(r["domain"], r["benchmark_question_type"], r["question_id"])
                 for r in csv.DictReader(stream) if r["split"] == "analysis" and r["decision"] == "W"}
    if not cases <= rows.keys():
        raise ValueError("Some previously labeled failure cases are outside the analysis results")
    return {"questions": len(cases), "methods": {m: sum(verdicts[m][key] for key in cases) for m in METHODS}}


def markdown(result):
    lines = [
        "# Analysis metadata audit", "",
        "The group and speaker cohorts contain questions whose frozen parser recognizes one group or one speaker, "
        "respectively. For a first-person question, the recognized speaker can come from the asking-user ID. "
        "Matches measure metadata alignment. A message outside that scope can still be useful evidence.", "",
        "| Cohort | Questions | Metric | BM25 | Dense | 57 version |",
        "| --- | ---: | --- | ---: | ---: | ---: |",
    ]
    for key, label in (("group", "One recognized group"), ("speaker", "One recognized speaker")):
        cohort = result[key]
        for field, metric, n in (("matching_slots", "Matching slots", cohort["slots"]),
                                 ("questions_with_a_match", "Questions with a match", cohort["questions"])):
            counts = [f'{cohort["methods"][method][field]}/{n}' for method in METHODS]
            lines.append(f"| {label} | {cohort['questions']} | {metric} | " + " | ".join(counts) + " |")
    historical = result["prior_speaker_group_errors"]
    lines += ["", f"Part 2 had {historical['questions']} distinct analysis questions with a speaker, group or scope "
              "error on at least one archived baseline. On this fixed diagnostic subset, the new runs answered "
              + ", ".join(f"{historical['methods'][m]}/{historical['questions']} ({label})"
                          for m, label in zip(METHODS, LABELS, strict=True))
              + ". The current counts are frozen judge outcomes for those questions.", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    rows, verdicts, _ = load_results(args.directory)
    messages = metadata()
    result = {
        "group": alignment(rows, messages, "groups", "_channel"),
        "speaker": alignment(rows, messages, "speakers", "author"),
        "prior_speaker_group_errors": historical_failures(rows, verdicts),
    }
    (args.directory / "metadata_audit.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    (args.directory / "metadata_audit.md").write_text(markdown(result), encoding="utf-8")
    print(markdown(result))


if __name__ == "__main__":
    main()
