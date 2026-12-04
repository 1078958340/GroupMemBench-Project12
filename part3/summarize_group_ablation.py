"""Check the group-score ablation and summarize paired development results."""

import argparse
import json
from collections import Counter, defaultdict
from math import isclose
from pathlib import Path

from baselines.rag_common.eval_lib import load_conversation_messages
from nlp12_local.prepare_splits import DOMAINS, QTYPES, ROOT, read_jsonl
from nlp12_part3.hybrid import (
    GROUP_ABLATION_POOL_DEPTH,
    GROUP_ABLATION_PROTECTED,
    GROUP_ABLATION_REPLACEMENTS,
    GROUP_ABLATION_WEIGHTS,
)
from nlp12_part3.retrieval import normalized_phrase
from nlp12_part3.run import SPLIT_SHA256, TOP_K

from .summarize import DEV_SUPPORT, read_run

CONTENT, GROUP = GROUP_ABLATION_WEIGHTS


def validate_trace(row, weight, key):
    trace = row["retrieval"]
    candidates = trace["candidates"]
    by_id = {item["message_id"]: item for item in candidates}
    depth = GROUP_ABLATION_POOL_DEPTH
    if len(by_id) != len(candidates) or trace["group_weight"] != weight:
        raise ValueError(f"Invalid candidate trace at {key}")
    for field in ("bm25_rank", "dense_rank"):
        if sorted(item[field] for item in candidates if item[field] <= depth) != list(range(1, depth + 1)):
            raise ValueError(f"Incomplete {field} shortlist at {key}")
    if any(min(item["bm25_rank"], item["dense_rank"]) > depth for item in candidates):
        raise ValueError(f"Candidate outside both shortlists at {key}")

    topics_by_group = defaultdict(list)
    for item in candidates:
        topics_by_group[item["group"]].append(item["topic_score"])
        content = (1 / (12 + item["bm25_rank"]) + 0.65 / (12 + item["dense_rank"])) / (1.65 / 13)
        score = item["content_score"] + weight * trace["group_scores"][item["group"]]
        if not isclose(item["content_score"], content) or not isclose(item["score"], score):
            raise ValueError(f"Ablation score mismatch at {key}, {item['message_id']}")
    for group, scores in topics_by_group.items():
        highest = sorted(scores, reverse=True)[:2]
        if not isclose(trace["group_scores"][group], sum(highest) / len(highest)):
            raise ValueError(f"Group score is not the mean of the top two at {key}, {group}")

    original = sorted(candidates, key=lambda item: item["bm25_rank"])[:TOP_K]
    baseline = [item["message_id"] for item in original]
    evidence = row["retrieved_message_ids"]
    if (baseline != trace["baseline_message_ids"] or len(evidence) != TOP_K or len(set(evidence)) != TOP_K
            or evidence[:GROUP_ABLATION_PROTECTED] != baseline[:GROUP_ABLATION_PROTECTED]
            or len(set(evidence) - set(baseline)) > GROUP_ABLATION_REPLACEMENTS
            or trace["selected"] != [by_id[mid] for mid in evidence]):
        raise ValueError(f"Evidence violated the anchor, pool, or replacement limit at {key}")

    ranked_ids = [item["message_id"] for item in candidates]
    candidate_scores = [item["score"] for item in candidates]
    if candidate_scores != sorted(candidate_scores, reverse=True):
        raise ValueError(f"Candidate scores are misordered at {key}")
    locked = GROUP_ABLATION_PROTECTED
    tail = [mid for mid in ranked_ids if mid not in baseline[:locked]]
    retained = [mid for mid in tail if mid in baseline][:TOP_K - locked - GROUP_ABLATION_REPLACEMENTS]
    top_remaining = [mid for mid in tail if mid not in retained][:TOP_K - locked - len(retained)]
    if evidence[locked:] != sorted(retained + top_remaining, key=tail.index):
        raise ValueError(f"Selected tail does not match the constrained ranking at {key}")
    return {mid: {field: value for field, value in item.items() if field != "score"} for mid, item in by_id.items()}


def read_pairs(directory, retrieval_only):
    pairs = {}
    for domain in DOMAINS:
        folder = directory / domain
        config = json.loads((folder / "run_config.json").read_text(encoding="utf-8"))
        if (config["split"] != "dev" or config["top_k"] != TOP_K or config["retrieval_only"] != retrieval_only
                or config["split_manifest_sha256"] != SPLIT_SHA256 or set(config["methods"]) != set(GROUP_ABLATION_WEIGHTS)):
            raise ValueError(f"Unexpected experiment configuration at {folder}")
        for kind in QTYPES:
            expected_ids = config["selected_question_ids"].get(kind, [])
            if not expected_ids:
                continue
            a_rows = read_jsonl(folder / f"{CONTENT}__{kind}.jsonl")
            b_rows = read_jsonl(folder / f"{GROUP}__{kind}.jsonl")
            for qid, a, b in zip(expected_ids, a_rows, b_rows, strict=True):
                key = (domain, kind, qid)
                a_pool = validate_trace(a, GROUP_ABLATION_WEIGHTS[CONTENT], key)
                b_pool = validate_trace(b, GROUP_ABLATION_WEIGHTS[GROUP], key)
                if (tuple(a[field] for field in ("domain", "qtype", "question_id", "split", "method")) != (*key, "dev", CONTENT)
                        or tuple(b[field] for field in ("domain", "qtype", "question_id", "split", "method")) != (*key, "dev", GROUP)
                        or a_pool != b_pool or a["retrieval"]["group_scores"] != b["retrieval"]["group_scores"]):
                    raise ValueError(f"Arms do not share candidate inputs at {key}")
                pairs[key] = (a, b, a_pool)
    return pairs


def inferred_target_group(question, groups, phases):
    phrase = f" {normalized_phrase(question)} "
    named_groups = [group for name, group in groups.items() if name in phrase]
    named_phases = [name for name in phases if f" {name} " in phrase]
    # Strip nested names when the question gives the more specific stage name.
    longest_phases = [name for name in named_phases if not any(
        f" {name} " in f" {other} " for other in named_phases if name != other
    )]
    possible_groups = phases[longest_phases[0]] if len(longest_phases) == 1 else set()
    phase_group = next(iter(possible_groups)) if len(possible_groups) == 1 else None
    if len(named_groups) == 1 and phase_group in {None, named_groups[0]}:
        return named_groups[0], "Named group"
    if not named_groups and phase_group:
        return phase_group, "Phase unique to one group"
    return None, None


def show_group_counts(pairs):
    counts = defaultdict(Counter)
    for domain in DOMAINS:
        corpus = ROOT / "data/final" / domain / f"synthetic_domain_channels_rolevariants_{domain}.json"
        groups = {}
        phases = defaultdict(set)
        for message in load_conversation_messages(corpus):
            group = message["_channel"]
            groups[f" {normalized_phrase(group)} "] = group
            phase = normalized_phrase(message.get("phase_name") or "")
            if len(phase.split()) >= 2:
                phases[phase].add(group)
        for (case_domain, _, _), (a, b, pool) in pairs.items():
            if case_domain != domain:
                continue
            group, source = inferred_target_group(a["query"], groups, phases)
            if not group:
                continue
            outside_a, outside_b = (sum(pool[mid]["group"] != group for mid in row["retrieved_message_ids"])
                                    for row in (a, b))
            for label in (source, domain, "Overall"):
                counts[label].update(questions=1, a=outside_a, b=outside_b,
                                     fewer=outside_b < outside_a, more=outside_b > outside_a)
    print("\n| Target group proxy | Questions | A slots outside | B slots outside | B fewer questions | B more questions |")
    print("| --- | ---: | ---: | ---: | ---: | ---: |")
    for label in ("Named group", "Phase unique to one group", *DOMAINS, "Overall"):
        row = counts[label]
        print(f"| {label} | {row['questions']} | {row['a']} | {row['b']} | {row['fewer']} | {row['more']} |")


def show_summary(pairs, verdicts):
    count = Counter()
    for key, (a, b, pool) in pairs.items():
        left, right = a["retrieved_message_ids"], b["retrieved_message_ids"]
        swap = set(left) != set(right)
        count["membership"] += swap
        count["order_only"] += left != right and not swap
        count["group_mix"] += Counter(pool[mid]["group"] for mid in left) != Counter(pool[mid]["group"] for mid in right)
        if verdicts is not None:
            a_ok, b_ok = verdicts[CONTENT][key], verdicts[GROUP][key]
            if left == right and (a_ok != b_ok or a["agent_answer"] != b["agent_answer"] or a["judge_answer"] != b["judge_answer"]):
                raise ValueError(f"Identical evidence received a different QA result at {key}")

    low, high = min(len(pool) for _, _, pool in pairs.values()), max(len(pool) for _, _, pool in pairs.values())
    print(f"Validated {len(pairs)} pairs. Shared candidate pool size {low}–{high}.")
    print(f"{count['membership']} membership changes, {count['order_only']} order-only changes, {count['group_mix']} changes to group counts.\n")
    if verdicts is not None:
        if any(set(results) != set(pairs) for results in verdicts.values()):
            raise ValueError("The accuracy results do not cover the verified pair set")
        print("| Slice | A correct | B correct | Wrong → correct | Correct → wrong |")
        print("| --- | ---: | ---: | ---: | ---: |")
        for name in (*DOMAINS, *QTYPES, "Overall"):
            keys = [key for key in pairs if name in key[:2] or name == "Overall"]
            left, right = ([verdicts[method][key] for key in keys] for method in (CONTENT, GROUP))
            wins = sum(new and not old for old, new in zip(left, right, strict=True))
            losses = sum(old and not new for old, new in zip(left, right, strict=True))
            print(f"| {name} | {sum(left)}/{len(keys)} ({sum(left) / len(keys):.2%}) | "
                  f"{sum(right)}/{len(keys)} ({sum(right) / len(keys):.2%}) | {wins} | {losses} |")
        show_group_counts(pairs)

    print("\n| Question | Part 2 support IDs in shared pool | A top-10 rank | B top-10 rank |")
    print("| --- | --- | --- | --- |")
    for (domain, _, qid), (a, b, pool) in sorted(pairs.items()):
        support = DEV_SUPPORT.get((domain, qid))
        if not support:
            continue
        membership = ", ".join(mid for mid in support if mid in pool) or "—"
        ranks = []
        for row in (a, b):
            evidence = row["retrieved_message_ids"]
            ranks.append(", ".join(f"{mid} #{evidence.index(mid) + 1}" for mid in support if mid in evidence) or "—")
        print(f"| {domain} {qid} | {membership} | {ranks[0]} | {ranks[1]} |")

    if verdicts is None:
        print("\n| Question | Pool size | A-only evidence | B-only evidence |")
        print("| --- | ---: | --- | --- |")
        for (domain, _, qid), (a, b, pool) in sorted(pairs.items()):
            left, right = a["retrieved_message_ids"], b["retrieved_message_ids"]
            removed = ", ".join(mid for mid in left if mid not in right) or "—"
            added = ", ".join(mid for mid in right if mid not in left) or "—"
            print(f"| {domain} {qid} | {len(pool)} | {removed} | {added} |")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--retrieval-only", action="store_true", help="Check a retrieval-only development smoke run")
    args = parser.parse_args()
    pairs = read_pairs(args.directory, args.retrieval_only)
    if not pairs:
        parser.error("No development pairs were found")
    verdicts = None if args.retrieval_only else read_run(args.directory, "dev")
    show_summary(pairs, verdicts)


if __name__ == "__main__":
    main()
