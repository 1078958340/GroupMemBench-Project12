"""Recompute the paired accuracy tables from a completed Part 3 run."""

import argparse
import json
from collections import Counter
from pathlib import Path

from baselines.rag_common.eval_lib import parse_judgment
from nlp12_local.prepare_splits import DOMAINS, QTYPES, ROOT, read_jsonl, sha256
from nlp12_part3.run import SPLIT_SHA256, TOP_K

SCOPE_CONTROL = "hybrid_scope_query"
# Direct support from the Part 2 case notes. Earlier proposals and distractors are excluded.
DEV_SUPPORT = {
    ("Finance", "knowledge_update_14"): ("Msg_2649",),
    ("Technology", "term_ambiguity_19"): ("Msg_6252", "Msg_6929"),
    ("Technology", "user_implicit_8"): ("Msg_5288",),
    ("Technology", "user_implicit_26"): ("Msg_9070",),
}


def read_run(directory, split, allow_subset=False, *, with_evidence=False):
    trace_by_method = {}
    split_root = ROOT / "splits/nlp12_v1"
    if sha256(split_root / "manifest.json") != SPLIT_SHA256:
        raise ValueError("Freeze manifest SHA-256 mismatch")
    for domain in DOMAINS:
        folder = directory / domain
        config = json.loads((folder / "run_config.json").read_text(encoding="utf-8"))
        summary = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
        if config["split"] != split or config["top_k"] != TOP_K or config["retrieval_only"]:
            raise ValueError(f"Unexpected protocol in {folder}")
        methods = set(config["methods"])
        if trace_by_method and methods != set(trace_by_method):
            raise ValueError(f"Methods differ between domains in {directory}")
        for method in config["methods"]:
            result = trace_by_method.setdefault(method, {})
            verdicts = Counter()
            for qtype in QTYPES:
                questions = read_jsonl(split_root / split / domain / f"{qtype}.jsonl")
                selected = config["selected_question_ids"].get(qtype, [])
                if allow_subset:
                    choices = set(selected)
                    questions = [q for q in questions if q["id"] in choices]
                if not questions:
                    continue
                if selected != [q["id"] for q in questions]:
                    raise ValueError(f"Selected IDs do not match the expected split at {folder}")
                file = folder / f"{method}__{qtype}.jsonl"
                rows = read_jsonl(file)
                for row, question in zip(rows, questions, strict=True):
                    key = (domain, qtype, question["id"])
                    if (key in result or row["question_id"] != question["id"] or row["query"] != question["question"]
                            or row["reference_answer"] != question["answer"]):
                        raise ValueError(f"Invalid row identity in {file}: {key}")
                    evidence = row["retrieved_message_ids"]
                    if len(set(evidence)) != TOP_K or len(evidence) != TOP_K:
                        raise ValueError(f"Invalid evidence budget in {file}: {key}")
                    if evidence != [item["message_id"] for item in row["retrieval"]["selected"]]:
                        raise ValueError(f"Output evidence and trace disagree in {file}: {key}")
                    verdict = parse_judgment(row["judge_answer"])
                    verdicts[verdict] += 1
                    result[key] = (verdict is True, evidence) if with_evidence else verdict is True
            recorded = summary["overall"][method]
            if (recorded["correct"], recorded["total"], recorded["unclear"]) != (
                verdicts[True], sum(verdicts.values()), verdicts[None],
            ):
                raise ValueError(f"Per-question verdicts disagree with the summary in {folder}")
    return trace_by_method


def show_tables(trace_by_method):
    methods = list(trace_by_method)
    print("| Question type | " + " | ".join(methods) + " |")
    print("| --- | " + " | ".join("---:" for _ in methods) + " |")
    for qtype in (*QTYPES, "overall"):
        cells = []
        for rows in trace_by_method.values():
            verdicts = [ok for (_, kind, _), ok in rows.items() if kind == qtype or qtype == "overall"]
            cells.append(f"{sum(verdicts)}/{len(verdicts)} ({sum(verdicts) / len(verdicts):.2%})" if verdicts else "—")
        print(f"| {qtype} | " + " | ".join(cells) + " |")
    baselines = [name for name in ("bm25", "dense") if name in trace_by_method]
    if baselines:
        strongest = max(baselines, key=lambda name: sum(trace_by_method[name].values()))
        base = trace_by_method[strongest]
        print(f"\nPaired comparison against {strongest}")
        for method, proposed in trace_by_method.items():
            if method == strongest:
                continue
            recovered = sum(proposed[key] and not ok for key, ok in base.items())
            regressed = sum(ok and not proposed[key] for key, ok in base.items())
            print(f"{method}: {recovered} wrong → correct, {regressed} correct → wrong")


def pilot_keys(filename):
    path = ROOT / "part3/configs" / filename
    sample = json.loads(path.read_text(encoding="utf-8"))
    if sample["split"] != "dev":
        raise ValueError(f"Expected a development sample at {path}")
    return {
        (domain, kind, question_id)
        for domain, groups in sample["selected_question_ids"].items()
        for kind, ids in groups.items() for question_id in ids
    }


def show_scope_comparison(trace_by_method, pilot_only):
    control = trace_by_method[SCOPE_CONTROL]
    keys = set(control)
    stratified = pilot_keys("pilot36.json")
    pilot = pilot_keys("part2_pilot48.json")
    if len(stratified) != 36 or len(pilot) != 48 or not stratified < pilot or not pilot <= keys:
        raise ValueError("The run does not cover the two fixed cohorts")
    if (pilot_only and keys != pilot) or (not pilot_only and len(keys - pilot) != 80):
        raise ValueError("Expected exactly the 48-question pilot or the full 128-question development split")
    cohorts = [("Stratified", stratified), ("Diagnostic", pilot - stratified), ("Pilot total", pilot)]
    if not pilot_only:
        cohorts.extend([("Outside pilot", keys - pilot), ("Development total", keys)])

    print("| Cohort | Method | Correct | Wrong → correct | Correct → wrong | Evidence changed |")
    print("| --- | --- | ---: | ---: | ---: | ---: |")
    for name, subset in cohorts:
        for method, rows in trace_by_method.items():
            if set(rows) != keys:
                raise ValueError(f"Question identities differ for {method}")
            correct = recovered = regressed = changed = 0
            for key in subset:
                old_ok, old_evidence = control[key]
                ok, evidence = rows[key]
                correct += ok
                recovered += ok and not old_ok
                regressed += old_ok and not ok
                changed += evidence != old_evidence
                if evidence == old_evidence and ok != old_ok:
                    raise ValueError(f"The verdict changed for identical evidence at {method}: {key}")
            print(f"| {name} | {method} | {correct}/{len(subset)} | {recovered} | {regressed} | {changed} |")

    print("\n| Domain | Question | Method | Support ID and top-10 rank | Verdict |")
    print("| --- | --- | --- | --- | --- |")
    for key in sorted(keys):
        domain, _, question_id = key
        support = DEV_SUPPORT.get((domain, question_id))
        if not support:
            continue
        for method, rows in trace_by_method.items():
            ok, evidence = rows[key]
            hits = ", ".join(f"{mid} #{evidence.index(mid) + 1}" for mid in support if mid in evidence) or "—"
            verdict = "Correct" if ok else "Incorrect"
            print(f"| {domain} | {question_id} | {method} | {hits} | {verdict} |")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--split", choices=("dev", "analysis", "test"), required=True)
    parser.add_argument("--allow-subset", action="store_true")
    parser.add_argument("--scope-dev-cohorts", action="store_true")
    args = parser.parse_args()
    if args.scope_dev_cohorts and args.split != "dev":
        parser.error("Scope cohorts are defined in the development split")
    records = read_run(args.directory, args.split, args.allow_subset, with_evidence=args.scope_dev_cohorts)
    if args.scope_dev_cohorts:
        show_scope_comparison(records, args.allow_subset)
    else:
        show_tables(records)


if __name__ == "__main__":
    main()
