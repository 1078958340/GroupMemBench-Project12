"""Verify the temporal retrieval experiment and report hits on reviewed evidence."""

import argparse
import json
from collections import Counter
from math import isclose
from pathlib import Path

from nlp12_local.prepare_splits import DOMAINS, ROOT, read_jsonl, sha256
from nlp12_part3.evidence import (
    EVIDENCE_COMPLEMENT,
    EVIDENCE_POOL,
    EVIDENCE_REFERENCE,
    EVIDENCE_RELEVANCE,
    LOCAL_DEPTH,
    PROTECTED,
    REPLACEMENTS,
)
from nlp12_part3.run import SPLIT_SHA256, TOP_K

SWAP_METHODS = (EVIDENCE_RELEVANCE, EVIDENCE_COMPLEMENT)
LABELS = ROOT / "part3/configs/event_temporal_support.json"


def read_temporal(directory, domain, methods, questions):
    folder = directory / domain
    config = json.loads((folder / "run_config.json").read_text(encoding="utf-8"))
    if (config["split"] != "dev" or config["top_k"] != TOP_K or not config["retrieval_only"]
            or config["split_manifest_sha256"] != SPLIT_SHA256 or config["methods"] != list(methods)
            or config["selected_question_ids"] != {"temporal": questions}):
        raise ValueError(f"Unexpected temporal retrieval configuration at {folder}")
    results = []
    for method in methods:
        rows = read_jsonl(folder / f"{method}__temporal.jsonl")
        expected = [(domain, "dev", "temporal", method, qid) for qid in questions]
        actual = [tuple(row[key] for key in ("domain", "split", "qtype", "method", "question_id")) for row in rows]
        if actual != expected:
            raise ValueError(f"Question identity mismatch at {folder}, {method}")
        results.append(rows)
    return results


def check_pool(row):
    trace = row["retrieval"]
    sources = trace["candidate_sources"]
    candidates = trace["candidates"]
    pool = {item["message_id"]: item for item in candidates}
    if len(pool) != len(candidates) or set(pool) != set().union(*map(set, sources.values())):
        raise ValueError(f"Invalid candidate pool at {row['question_id']}")
    for source, rank in (("bm25", "bm25_rank"), ("e5", "dense_rank"), ("event_bm25", "event_bm25_rank")):
        if [pool[mid][rank] for mid in sources[source]] != list(range(1, LOCAL_DEPTH + 1)):
            raise ValueError(f"Incorrect top {LOCAL_DEPTH} for {source} at {row['question_id']}")
    evidence = row["retrieved_message_ids"]
    if len(evidence) != TOP_K or len(set(evidence)) != TOP_K or [pool[mid] for mid in evidence] != trace["selected"]:
        raise ValueError(f"Invalid selected evidence at {row['question_id']}")
    if trace["baseline_message_ids"] != sources["bm25"][:TOP_K]:
        raise ValueError(f"Invalid initial BM25 evidence at {row['question_id']}")
    if row["method"] == EVIDENCE_POOL:
        if trace["swaps"] or evidence != sources["scope_reference"]:
            raise ValueError(f"Pool probe changed the reference evidence at {row['question_id']}")
    else:
        current = trace["baseline_message_ids"].copy()
        if len(trace["swaps"]) > REPLACEMENTS:
            raise ValueError(f"Replacement limit exceeded at {row['question_id']}")
        for swap in trace["swaps"]:
            position, old, new = swap["position"] - 1, swap["removed"], swap["added"]
            gain = swap["relevance_delta"] + swap["topic_delta"] + swap["cue_delta"] - swap["redundancy_delta"]
            if (not PROTECTED <= position < TOP_K or current[position] != old or new in current
                    or new not in pool or gain <= 0 or not isclose(gain, swap["gain"], abs_tol=1e-7)):
                raise ValueError(f"Invalid replacement at {row['question_id']}")
            current[position] = new
        if evidence != current:
            raise ValueError(f"Final evidence does not follow the recorded replacements at {row['question_id']}")
    return {mid: {k: v for k, v in item.items() if k != "event_cues"} for mid, item in pool.items()}


def matches(sorted_ids, support):
    return ", ".join(f"{mid} #{rank}" for rank, mid in enumerate(sorted_ids, 1) if mid in support) or "—"


def report_temporal(pool_dir, swap_dir, labels_file):
    labels = json.loads(labels_file.read_text(encoding="utf-8"))
    if labels["split"] != "dev" or labels["question_type"] != "temporal":
        raise ValueError("Expected evidence annotations for development temporal questions")
    split = ROOT / "splits/nlp12_v1"
    manifest = split / "manifest.json"
    if sha256(manifest) != SPLIT_SHA256:
        raise ValueError("Frozen split manifest mismatch")
    manifest_files = json.loads(manifest.read_text(encoding="utf-8"))["files"]
    totals = Counter()
    print("| Domain | Question | Support IDs in old pool | Support in event BM25 top 32 | New support IDs in pool | 57-version top 10 | Relevance top 10 | Complement top 10 |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for domain in DOMAINS:
        relative = f"dev/{domain}/temporal.jsonl"
        if sha256(split / relative) != manifest_files[relative]["sha256"]:
            raise ValueError(f"Frozen development file changed at {relative}")
        qids = [row["id"] for row in read_jsonl(split / relative)]
        supports = labels["cases"][domain]
        if set(supports) != set(qids) or not all(supports.values()):
            raise ValueError(f"Review does not cover every development temporal question in {domain}")
        reference, = read_temporal(pool_dir, domain, (EVIDENCE_POOL,), qids)
        relevance, complement = read_temporal(swap_dir, domain, SWAP_METHODS, qids)
        for qid, ref, a, b in zip(qids, reference, relevance, complement, strict=True):
            support = set(supports[qid])
            sources = ref["retrieval"]["candidate_sources"]
            pool = check_pool(ref)
            for row in (a, b):
                if check_pool(row) != pool or row["retrieval"]["candidate_sources"] != sources:
                    raise ValueError(f"Arms do not share the checked pool at {domain}/{qid}")
            old = set(sources["bm25"] + sources["e5"] + sources["scope_reference"])
            new = set(pool) - old
            evidence = [row["retrieved_message_ids"] for row in (ref, a, b)]
            cells = [domain, qid, ", ".join(sorted(old & support)) or "—",
                     matches(sources["event_bm25"], support), ", ".join(sorted(new & support)) or "—"]
            print("| " + " | ".join(cells + [matches(ids, support) for ids in evidence]) + " |")
            totals["questions"] += 1
            totals["old_pool"] += bool(old & support)
            totals["new_pool"] += bool(set(pool) & support)
            totals["old_supports"] += len(old & support)
            totals["new_supports"] += len(set(pool) & support)
            ref_hit = bool(set(evidence[0]) & support)
            for name, ids in zip(("reference", "relevance", "complement"), evidence, strict=True):
                hit = bool(set(ids) & support)
                totals[f"{name}_top10"] += hit
                totals[f"{name}_supports"] += len(set(ids) & support)
                totals[f"{name}_gains"] += hit and not ref_hit
                totals[f"{name}_losses"] += ref_hit and not hit

    print("\n| Evidence measure | Covered questions | Verified message hits | Gained vs 57 | Lost vs 57 |")
    print("| --- | ---: | ---: | ---: | ---: |")
    for key, label in (("old", "Original pool"), ("new", "Expanded pool")):
        print(f"| {label} | {totals[f'{key}_pool']}/{totals['questions']} | {totals[f'{key}_supports']} | — | — |")
    for key in ("reference", "relevance", "complement"):
        print(f"| {key.title()} top 10 | {totals[f'{key}_top10']}/{totals['questions']} | {totals[f'{key}_supports']} "
              f"| {totals[f'{key}_gains']} | {totals[f'{key}_losses']} |")


def report_qa(directory):
    from .summarize import read_run

    verdicts = read_run(directory, "dev")
    baseline = verdicts[EVIDENCE_REFERENCE]
    if set(verdicts) != {EVIDENCE_REFERENCE, *SWAP_METHODS} or any(rows.keys() != baseline.keys() for rows in verdicts.values()):
        raise ValueError("Full development QA is missing a paired method")
    print("\n| Slice | Method | Correct | Wrong → correct vs 57 | Correct → wrong vs 57 |")
    print("| --- | --- | ---: | ---: | ---: |")
    for name in ("All", *DOMAINS, "Temporal", "Non-temporal"):
        keys = [key for key in baseline if name == "All" or name == key[0]
                or (name == "Temporal" and key[1] == "temporal") or (name == "Non-temporal" and key[1] != "temporal")]
        for method, rows in verdicts.items():
            correct = sum(rows[key] for key in keys)
            wins = sum(rows[key] and not baseline[key] for key in keys)
            losses = sum(baseline[key] and not rows[key] for key in keys)
            print(f"| {name} | {method} | {correct}/{len(keys)} ({correct / len(keys):.2%}) | {wins} | {losses} |")
    print("\n| Domain | Temporal question | 57-version verdict | Relevance verdict | Complement verdict |")
    print("| --- | --- | --- | --- | --- |")
    for key in baseline:
        if key[1] == "temporal":
            marks = ["Correct" if verdicts[method][key] else "Incorrect" for method in (EVIDENCE_REFERENCE, *SWAP_METHODS)]
            print(f"| {key[0]} | {key[2]} | " + " | ".join(marks) + " |")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pool_directory", type=Path)
    parser.add_argument("swap_directory", type=Path)
    parser.add_argument("--labels", type=Path, default=LABELS)
    parser.add_argument("--qa-run", type=Path)
    args = parser.parse_args()
    report_temporal(args.pool_directory, args.swap_directory, args.labels)
    if args.qa_run:
        report_qa(args.qa_run)


if __name__ == "__main__":
    main()
