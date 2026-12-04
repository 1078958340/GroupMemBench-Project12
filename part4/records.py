"""Read the submitted result archives without loading models."""

import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUTHORS = "HUhaoxiang and Liaojiamin"
TITLE = "Speaker- and Group-Aware Memory Retrieval"
REPOSITORY = "https://github.com/1078958340/GroupMemBench-Project12"
DOMAINS = ("Finance", "Technology")
TYPES = (
    ("abstention", "Abstention"),
    ("knowledge_update", "Knowledge update"),
    ("multi_hop", "Multi-hop"),
    ("temporal", "Temporal"),
    ("term_ambiguity", "Term ambiguity"),
    ("user_implicit", "User-implicit"),
)
METHODS = ("bm25", "dense", "hybrid_scope_budget_topic")
METHOD_LABELS = ("BM25", "Dense E5", "Scope + topic")
ANALYSIS = ROOT / "part3/results/part3_final57_analysis_20261203_v1"
TEST = ROOT / "part3/results/part3_final57_test_20261204_v1"
POSTHOC = ROOT / "part3/results/part3_posthoc_scope52_test_20261204_v1"
ARCHIVES = {"analysis": ANALYSIS, "test": TEST}
DEVELOPMENT = ROOT / "part3/results/part3_scope_combination_dev_20261203_v1"
ABLATIONS = ROOT / "part3/results/part3_scope_ablation_dev_20261203_v1"
FAILURES = (
    ("N", "Answerable question left unanswered"),
    ("X", "Wrong fact or decision condition"),
    ("T", "Wrong time, state or version"),
    ("M", "Required detail missing"),
    ("W", "Wrong speaker, entity, group or scope"),
    ("H", "Definite answer without evidence"),
    ("F", "Output incomplete or wrong format"),
)
VARIANTS = (
    ("hybrid_scope_query", "Earlier scope-query policy"),
    (METHODS[-1], "Scope + topic (frozen)"),
    ("hybrid_scope_tail57", "Tail replacement from selected ten"),
    ("hybrid_scope_first", "Scope-first candidate pool"),
    ("hybrid_scope_relation", "Direct-relation boost"),
    ("hybrid_scope_deduplicate", "Fact deduplication"),
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def score(value):
    correct, total = value
    return f"{correct}/{total}" if total else "-"


def percent(value):
    correct, total = value
    return f"{correct / total:.2%}" if total else "-"


def count_table(loader, labels, methods):
    counts = {}
    for key, _ in (*TYPES, ("overall", "Overall")):
        results = []
        for label, method in zip(labels, methods, strict=True):
            picked = [loader(label, domain, method) for domain in DOMAINS]
            if key == "overall":
                cells = [summary["overall"][method] for summary in picked]
            else:
                cells = [cell for summary in picked for cell in summary["cells"]
                         if cell["qtype"] == key and cell["method"] == method]
            results.append(tuple(sum(cell[field] for cell in cells) for field in ("correct", "total")))
        counts[key] = results
    return counts


def baseline_counts():
    def load(split, domain, _method):
        return read_json(ROOT / "part1/results" / split / domain / "summary.json")

    return count_table(load, ("dev", "dev", "analysis", "analysis"), METHODS[:2] * 2)


def failure_counts():
    with (ROOT / "part2/Part2_Final_Reviewed_Answers.csv").open(encoding="utf-8", newline="") as stream:
        return Counter(row["decision"] for row in csv.DictReader(stream))


def development_counts():
    counts = {}
    for archive in (DEVELOPMENT, ABLATIONS):
        domains = [read_json(archive / domain / "summary.json")["overall"] for domain in DOMAINS]
        for method in domains[0]:
            pair = tuple(sum(domain[method][field] for domain in domains) for field in ("correct", "total"))
            if method in counts and counts[method] != pair:
                raise ValueError(f"Inconsistent development score for {method}")
            counts[method] = pair
    return counts


def summaries(archive, method):
    return [read_json(archive / "arms" / method / domain / "summary.json") for domain in DOMAINS]


def final_counts(archive):
    def load(_label, domain, method):
        return read_json(archive / "arms" / method / domain / "summary.json")

    return count_table(load, METHOD_LABELS, METHODS)


def resources(archive):
    results = []
    for method in METHODS:
        runs = summaries(archive, method)
        stats = [run["overall"][method] for run in runs]
        total = sum(s["total"] for s in stats)
        rank = sum(s["total"] * s["mean_retrieval_seconds"] for s in stats) / total
        embed = sum(s["total"] * s["mean_query_embedding_seconds"] for s in stats) / total
        results.append({
            "retrieval_ms": (rank + embed) * 1000,
            "answer_tokens": sum(s["answer"]["input_tokens"] for s in stats) / total,
            "judge_tokens": sum(s["judge"]["input_tokens"] for s in stats) / total,
            "peak_gib": max(run["peak_cuda_allocated_bytes"] for run in runs) / 2**30,
            "wall_seconds": sum(run["wall_seconds"] for run in runs),
        })
    return results


def question_rows(archive, domain, question_id):
    kind = question_id.rsplit("_", 1)[0]
    results = {}
    for method in METHODS:
        path = archive / "arms" / method / domain / f"{method}__{kind}.jsonl"
        if not path.is_file():
            raise ValueError(f"No {kind} records for {domain} in {archive.name}")
        matches = [row for row in read_jsonl(path) if row["question_id"] == question_id]
        if len(matches) != 1:
            raise ValueError(f"Expected one result for {domain}/{question_id} in {method}")
        results[method] = matches[0]
    return results


def analysis_support():
    support = read_json(ROOT / "part3/configs/final_analysis_support.json")["cases"]
    hits = dict.fromkeys(METHODS, 0)
    total = 0
    for domain, questions in support.items():
        for question_id, message_ids in questions.items():
            total += 1
            for method, row in question_rows(ANALYSIS, domain, question_id).items():
                hits[method] += bool(set(message_ids).intersection(row["retrieved_message_ids"]))
    return [(hits[method], total) for method in METHODS]
