"""Verify independent ablations of the 57-version retriever and report paired results."""

import argparse
import json
from collections import Counter
from pathlib import Path

from baselines.rag_common.eval_lib import format_retrieved_message, load_conversation_messages
from nlp12_local.prepare_splits import DOMAINS, QTYPES, ROOT, read_jsonl
from nlp12_part3.evidence import EVIDENCE_REFERENCE, PROTECTED, REPLACEMENTS
from nlp12_part3.scope_ablation import SCOPE_ABLATIONS, SCOPE_DEDUP, SCOPE_FIRST, SCOPE_RELATION, SCOPE_TAIL

from .summarize import DEV_SUPPORT, read_run
from .summarize_event_evidence import matches

METHODS = (EVIDENCE_REFERENCE, *SCOPE_ABLATIONS)
DISPLAY = ("57 version", "57 tail", "Scope first", "Direct relation", "Fact dedup")


def verified_support():
    labels = {key: set(ids) for key, ids in DEV_SUPPORT.items()}
    for filename in ("event_temporal_support.json", "scope_ablation_support.json"):
        path = ROOT / "part3/configs" / filename
        annotations = json.loads(path.read_text(encoding="utf-8"))
        if annotations["split"] != "dev":
            raise ValueError(f"Expected development annotations at {path}")
        for domain, cases in annotations["cases"].items():
            for question_id, ids in cases.items():
                labels.setdefault((domain, question_id), set()).update(ids)
    return labels


def check_retrieval(ref, old_ref, arms):
    key = (ref["domain"], ref["question_id"])
    fields = ("question_id", "retrieved_message_ids", "retrieved_docs", "agent_answer", "judge_answer")
    if any(ref[field] != old_ref[field] for field in fields):
        raise ValueError(f"Archived 57-version control drift at {key}")
    original = ref["retrieved_message_ids"]
    baseline = ref["retrieval"]["baseline_message_ids"]
    for method, row in zip(SCOPE_ABLATIONS, arms, strict=True):
        trace = row["retrieval"]
        selected = row["retrieved_message_ids"]
        if row["question_id"] != key[1] or trace["baseline_message_ids"] != baseline or selected[:PROTECTED] != original[:PROTECTED]:
            raise ValueError(f"Pair or protected anchors differ at {key}, {method}")
        if method == SCOPE_TAIL:
            replay = original.copy()
            ablation = trace["ablation"]
            if ablation["start_message_ids"] != original or len(ablation["swaps"]) > REPLACEMENTS:
                raise ValueError(f"Tail process used a different starting set or budget at {key}")
            for swap in ablation["swaps"]:
                position = swap["position"] - 1
                if position < PROTECTED or replay[position] != swap["removed"] or swap["added"] in replay or swap["gain"] <= 0:
                    raise ValueError(f"Invalid positive tail swap at {key}")
                replay[position] = swap["added"]
            if selected != replay:
                raise ValueError(f"Tail swaps did not yield the recorded evidence at {key}")
        elif len(set(selected) - set(baseline)) > REPLACEMENTS:
            raise ValueError(f"BM25 replacement budget exceeded at {key}, {method}")
        if method in (SCOPE_RELATION, SCOPE_DEDUP):
            for field in ("metadata_coverage", "topic_coverage", "used_topic_coverage"):
                if trace["scope"].get(field) != ref["retrieval"]["scope"].get(field):
                    raise ValueError(f"Ranking-only method changed the original scope gate at {key}, {method}")
            if set(baseline) - set(original) != set(baseline) - set(selected):
                raise ValueError(f"Ranking-only method changed the original tail slots at {key}, {method}")
        if method == SCOPE_FIRST and not any(trace["scope"].get(field) for field in ("groups", "speakers", "phase")):
            if selected != original:
                raise ValueError(f"Scope-first changed an unscoped query at {key}")


def read_pairs(directory, reference):
    verdicts = read_run(directory, "dev")
    if tuple(verdicts) != METHODS:
        raise ValueError("Missing a paired ablation condition")
    pairs = {}
    for domain in DOMAINS:
        folder, archive = directory / domain, reference / domain
        config, old_config = [json.loads((path / "run_config.json").read_text(encoding="utf-8"))
                              for path in (folder, archive)]
        for key in ("split", "selected_question_ids", "seed", "top_k", "qa_batch_size", "models", "upstream",
                    "conversation_sha256", "split_manifest_sha256"):
            if config[key] != old_config[key]:
                raise ValueError(f"QA protocol differs at {domain}, {key}")
        for name in ("batch_qa.py", "run.py", "runtime.py"):
            source = f"nlp12_part3/{name}"
            if config["sources"][source] != old_config["sources"][source]:
                raise ValueError(f"QA adapter differs at {domain}, {source}")
        corpus = ROOT / "data/final" / domain / f"synthetic_domain_channels_rolevariants_{domain}.json"
        original = {m["msg_node"]: format_retrieved_message(m) for m in load_conversation_messages(corpus)}
        for qtype in QTYPES:
            old = read_jsonl(archive / f"{EVIDENCE_REFERENCE}__{qtype}.jsonl")
            cells = [read_jsonl(folder / f"{method}__{qtype}.jsonl") for method in METHODS]
            for previous, ref, *arms in zip(old, *cells, strict=True):
                key = (domain, qtype, ref["question_id"])
                check_retrieval(ref, previous, arms)
                seen_prompts = {}
                for row in [ref, *arms]:
                    evidence = tuple(row["retrieved_message_ids"])
                    answer = (row["agent_answer"], row["judge_answer"])
                    if row["retrieved_docs"] != [original[mid] for mid in evidence]:
                        raise ValueError(f"Evidence text differs from the standard raw message at {key}")
                    if seen_prompts.setdefault(evidence, answer) != answer:
                        raise ValueError(f"Same evidence order gave different QA results at {key}")
                pairs[key] = [tuple(row["retrieved_message_ids"]) for row in [ref, *arms]]
    if len(pairs) != 128:
        raise ValueError("Full development set missing")
    return pairs, verdicts


def report(pairs, verdicts, labels):
    print("Verified all 128 paired questions and 640 raw-message QA inputs against the frozen development protocol.")
    print("\n| Question type | " + " | ".join(DISPLAY) + " |")
    print("| --- | " + " | ".join(["---:"] * len(METHODS)) + " |")
    for qtype in (*QTYPES, "overall"):
        keys = [key for key in pairs if qtype in (key[1], "overall")]
        correct = [sum(verdicts[method][key] for key in keys) for method in METHODS]
        print(f"| {qtype} | " + " | ".join(f"{n}/{len(keys)} ({n / len(keys):.2%})" for n in correct) + " |")

    reviewed = {key: labels[(key[0], key[2])] for key in pairs if (key[0], key[2]) in labels}
    if len(reviewed) != len(labels):
        raise ValueError("Some evidence annotations are outside the development set")
    print("\n| Method | Evidence set changed | Order only | Wrong → correct | Correct → wrong | Reviewed questions hit | Support messages hit | Gained hits | Lost hits |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for index, method in enumerate(METHODS):
        counts = Counter()
        for key, selections in pairs.items():
            ref, proposed = selections[0], selections[index]
            baseline, correct = verdicts[EVIDENCE_REFERENCE][key], verdicts[method][key]
            counts["changed"] += set(proposed) != set(ref)
            counts["order"] += proposed != ref and set(proposed) == set(ref)
            counts["wins"] += correct and not baseline
            counts["losses"] += baseline and not correct
            if key in reviewed:
                old = set(ref) & reviewed[key]
                new = set(proposed) & reviewed[key]
                counts["hit"] += bool(new)
                counts["messages"] += len(new)
                counts["gained"] += bool(new and not old)
                counts["lost"] += bool(old and not new)
        print(f"| {DISPLAY[index]} | {counts['changed']} | {counts['order']} | {counts['wins']} | {counts['losses']} | "
              f"{counts['hit']}/{len(reviewed)} | {counts['messages']} | {counts['gained']} | {counts['lost']} |")

    print("\n| Reviewed question | " + " | ".join(DISPLAY) + " |")
    print("| --- | " + " | ".join(["---"] * len(METHODS)) + " |")
    for key, support in reviewed.items():
        print(f"| {key[0]} {key[2]} | " + " | ".join(matches(ids, support) for ids in pairs[key]) + " |")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("reference", type=Path)
    args = parser.parse_args()
    pairs, verdicts = read_pairs(args.directory, args.reference)
    report(pairs, verdicts, verified_support())


if __name__ == "__main__":
    main()
