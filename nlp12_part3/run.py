"""Run Project 12 retrieval experiments with the official QA prompts and judge."""

import argparse
import json
import os
import platform
import re
from dataclasses import asdict
from pathlib import Path
from time import perf_counter

from nlp12_local.prepare_splits import DOMAINS, QTYPES, ROOT, read_jsonl, sha256
from nlp12_local.run_baselines import verify_upstream, write_json

from .hybrid import HYBRID_METHODS
from .repair import DATE_ANNOTATION_METHODS, REPAIR_METHODS
from .retrieval import METHODS, RetrievalConfig

SPLIT_SHA256 = "473cde81d4f27757bab28e33f7236755c20a94d9c90030a0d406dc270c2b5dfd"
TOP_K = 10


def load_questions(split, domain, per_type, selected):
    root = ROOT / "splits/nlp12_v1"
    manifest_path = root / "manifest.json"
    if sha256(manifest_path) != SPLIT_SHA256:
        raise RuntimeError("Frozen manifest differs from the original experiment")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    rows = {}
    for qtype in QTYPES:
        source = ROOT / "questions" / domain / f"{qtype}.jsonl"
        if sha256(source) != manifest["config"]["sources"][f"{domain}/{qtype}"]:
            raise RuntimeError(f"Source questions changed at {source}")
        relative = f"{split}/{domain}/{qtype}.jsonl"
        path = root / relative
        entry = manifest["files"][relative]
        if sha256(path) != entry["sha256"]:
            raise RuntimeError(f"Frozen split changed at {path}")
        items = read_jsonl(path)
        if len(items) != entry["count"]:
            raise RuntimeError(f"Row count differs at {path}")
        if selected:
            items = [q for q in items if q["id"] in selected]
        rows[qtype] = items[:per_type] if per_type else items
    if selected and selected != {q["id"] for items in rows.values() for q in items}:
        raise ValueError("Some requested question IDs are absent from the selected split and domain")
    return {qtype: items for qtype, items in rows.items() if items}


def write_jsonl(path, rows):
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    temporary.replace(path)


def score_cell(rows, official):
    verdicts = [official.parse_judgment(row["judge_answer"]) for row in rows]
    return {
        "total": len(rows),
        "correct": sum(value is True for value in verdicts),
        "unclear": sum(value is None for value in verdicts),
    }


def sum_when_recorded(values):
    values = list(values)
    return None if None in values else sum(values)


def summarize(cells, retrieve_only, official):
    summaries = []
    overall = {}
    for (method, qtype), rows in cells.items():
        scores = {"total": len(rows)} if retrieve_only else score_cell(rows, official)
        summaries.append({"method": method, "qtype": qtype, **scores})
        entry = overall.setdefault(method, dict.fromkeys(scores, 0))
        for key, value in scores.items():
            entry[key] += value
    for method, entry in overall.items():
        rows = [row for (name, _), items in cells.items() if name == method for row in items]
        entry["mean_retrieval_seconds"] = sum(row["retrieval_seconds"] for row in rows) / len(rows)
        entry["mean_query_embedding_seconds"] = sum(
            row["retrieval"].get("query_embedding_seconds", 0.0) for row in rows
        ) / len(rows)
        if not retrieve_only:
            entry["accuracy"] = entry["correct"] / entry["total"]
            for stage in ("answer", "judge"):
                calls = [row["model_calls"][stage] for row in rows]
                entry[stage] = {
                    "input_tokens": sum_when_recorded(call["input_tokens"] for call in calls),
                    "generated_tokens": sum_when_recorded(call["generated_tokens"] for call in calls),
                    "total_seconds": sum(call["seconds"] for call in calls),
                    "length_stops": sum_when_recorded(
                        call["finish_reason"] == "length" if call["finish_reason"] else None for call in calls
                    ),
                    "exact_prompt_reuses": sum(call["reused"] for call in calls),
                    "calls_with_token_counts": sum(call["input_tokens"] is not None for call in calls),
                }
    return summaries, overall


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--domain", choices=DOMAINS, required=True)
    parser.add_argument("--split", choices=("dev", "analysis", "test"), required=True)
    parser.add_argument("--methods", choices=METHODS + HYBRID_METHODS + REPAIR_METHODS, nargs="+", required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--per-type", type=int, default=0)
    parser.add_argument("--question-ids", nargs="+", default=[])
    parser.add_argument("--retrieve-only", action="store_true")
    parser.add_argument("--qa-batch-size", type=int, default=16)
    parser.add_argument("--reuse-run-id", action="append", default=[])
    parser.add_argument("--qwen-path", type=Path, default=Path.home() / "models/Qwen3-8B")
    parser.add_argument("--e5-path", type=Path, default=Path.home() / "models/e5-base-v2")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.run_id):
        parser.error("run-id must use letters, digits, hyphens or underscores")
    if any(not re.fullmatch(r"[A-Za-z0-9_-]+", name) or name == args.run_id for name in args.reuse_run_id):
        parser.error("Reuse IDs must refer to separate completed runs")
    if args.reuse_run_id and (args.retrieve_only or args.split == "test"):
        parser.error("Replay is available for development and analysis QA runs")
    if args.per_type < 0 or args.qa_batch_size < 1 or len(args.methods) != len(set(args.methods)):
        parser.error("Request unique methods, a positive QA batch size and a nonnegative question count")
    if args.per_type and args.question_ids:
        parser.error("Use either --per-type or --question-ids")

    retrieval_config = RetrievalConfig(**json.loads(args.config.read_text(encoding="utf-8")))
    if retrieval_config.pool_size < TOP_K:
        parser.error(f"pool_size must be at least {TOP_K}")
    os.chdir(ROOT)
    upstream = verify_upstream()

    import numpy as np
    import torch
    from baselines.bm25.eval_benchmark import tokenize
    from baselines.rag_common import eval_lib as official
    from rank_bm25 import BM25Okapi

    from .batch_qa import run_batch_qa, search_text
    from .hybrid import HybridRetriever
    from .repair import EvidenceRepairs, relative_date_annotation
    from .replay import prime_qwen
    from .retrieval import StructuredRetriever
    from .runtime import MeasuredQwen, model_settings, passage_embeddings

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA must be available")
    started = perf_counter()
    torch.manual_seed(42)
    np.random.seed(42)
    torch.cuda.reset_peak_memory_stats()
    settings = model_settings(args.qwen_path.resolve(), args.e5_path.resolve())
    questions_by_type = load_questions(args.split, args.domain, args.per_type, set(args.question_ids))
    corpus = ROOT / "data/final" / args.domain / f"synthetic_domain_channels_rolevariants_{args.domain}.json"
    corpus_hash = sha256(corpus)
    messages = official.load_conversation_messages(str(corpus))
    if len(messages) < TOP_K:
        raise RuntimeError(f"Need at least {TOP_K} conversation messages")
    texts = [official.message_index_text(message) or " " for message in messages]
    directory = ROOT / "results/nlp12" / args.run_id / args.domain
    destination = directory / "run_config.json"
    config = {
        "domain": args.domain, "split": args.split, "methods": args.methods, "top_k": TOP_K,
        "retrieval_only": args.retrieve_only, "seed": 42, "retrieval": asdict(retrieval_config),
        "qa_batch_size": args.qa_batch_size,
        "reused_runs": args.reuse_run_id,
        "split_manifest_sha256": SPLIT_SHA256, "conversation_sha256": corpus_hash,
        "selected_question_ids": {qtype: [q["id"] for q in rows] for qtype, rows in questions_by_type.items()},
        "upstream": upstream, "python": platform.python_version(), "device": torch.cuda.get_device_name(),
        "cuda_runtime": torch.version.cuda, "models": settings,
        "sources": {
            path.relative_to(ROOT).as_posix(): sha256(path)
            for folder in ("nlp12_part3", "nlp12_local") for path in sorted((ROOT / folder).glob("*.py"))
        },
    }
    if destination.is_file():
        if json.loads(destination.read_text(encoding="utf-8")) != config:
            raise RuntimeError("Existing run configuration differs. Use a new run-id")
    else:
        write_json(destination, config)

    uses_fusion = HYBRID_METHODS + REPAIR_METHODS
    use_hybrid = any(method in uses_fusion for method in args.methods)
    bm25 = BM25Okapi([tokenize(text) for text in texts]) if "bm25" in args.methods or use_hybrid else None
    structured, cache_id = None, None
    if any(method != "bm25" for method in args.methods):
        e5, matrix, cache_id = passage_embeddings(args.domain, texts, corpus_hash, settings)
        structured = StructuredRetriever(messages, matrix, retrieval_config)
    hybrid = HybridRetriever(structured.graph, matrix, bm25, tokenize, retrieval_config, texts) if use_hybrid else None
    repair = EvidenceRepairs(hybrid) if any(method in REPAIR_METHODS for method in args.methods) else None
    qwen = None if args.retrieve_only else MeasuredQwen(args.qwen_path)
    if qwen is not None:
        agent_system = official.read_text("prompts/hipporag_agent_system.txt")
        judge_system = official.read_text("prompts/hipporag_judge_system.txt")
        if args.reuse_run_id:
            prime_qwen(
                qwen, [ROOT / "results/nlp12" / run / args.domain for run in args.reuse_run_id],
                config, {q["id"]: q for rows in questions_by_type.values() for q in rows},
                agent_system, judge_system,
            )
    setup_seconds = perf_counter() - started
    cells = {}
    query_embeddings = {}
    hybrid_queries = {}
    for method in args.methods:
        pending = []
        for qtype, questions in questions_by_type.items():
            path = directory / f"{method}__{qtype}.jsonl"
            if path.is_file():
                rows = read_jsonl(path)
                if [row["question_id"] for row in rows] != [q["id"] for q in questions]:
                    raise RuntimeError(f"Question order mismatch in existing results at {path}")
                cells[method, qtype] = rows
            else:
                pending.extend((qtype, question) for question in questions)
                cells[method, qtype] = []
        if not pending:
            continue

        traces = []
        def retrieve(query, k):
            _, question = pending[len(traces)]
            if query != search_text(question) or k != TOP_K:
                raise RuntimeError("The official retrieval call differs from the frozen protocol")
            begin = perf_counter()
            if method == "bm25":
                tokens = tokenize(query)
                scores = bm25.get_scores(tokens)
                indices = sorted(range(len(messages)), key=lambda i: scores[i], reverse=True)[:k] if tokens else []
                trace = {"selected": [
                    {"message_id": messages[i]["msg_node"], "score": float(scores[i])} for i in indices
                ]}
            else:
                if query not in query_embeddings:
                    begin_embedding = perf_counter()
                    vector = e5.encode([query], "query")[0]
                    query_embeddings[query] = (vector, perf_counter() - begin_embedding)
                vector, embedding_seconds = query_embeddings[query]
                begin = perf_counter()
                if method in uses_fusion:
                    if query not in hybrid_queries:
                        hybrid_queries[query] = hybrid.prepare(query, vector, question["question"], question.get("asking_user_id"))
                    ranker = repair if method in REPAIR_METHODS else hybrid
                    indices, trace = ranker.rank(hybrid_queries[query], method, k)
                else:
                    indices, trace = structured.rank(vector, question["question"], question.get("asking_user_id"), method, k)
                trace["query_embedding_seconds"] = embedding_seconds
            traces.append((indices, trace, perf_counter() - begin))
            return indices

        print(f"{args.domain}/{args.split}/{method}: {len(pending)} questions", flush=True)
        questions = [question for _, question in pending]
        if args.retrieve_only:
            for question in questions:
                retrieve(search_text(question), TOP_K)
            rows = iter({} for _ in pending)
        else:
            rows = run_batch_qa(
                questions, messages, retrieve, TOP_K, qwen, agent_system, judge_system, args.qa_batch_size,
                annotate_passage=relative_date_annotation if method in DATE_ANNOTATION_METHODS else None,
            )
        for index, (row, (qtype, question)) in enumerate(zip(rows, pending, strict=True)):
            indices, trace, seconds = traces[index]
            row.update(
                question_id=question["id"], domain=args.domain, qtype=qtype, split=args.split,
                method=method, retrieved_message_ids=[messages[i]["msg_node"] for i in indices],
                retrieval=trace, retrieval_seconds=seconds,
            )
            if not args.retrieve_only:
                row["reference_answer"] = question.get("answer", "")
            cell = cells[method, qtype]
            cell.append(row)
            if len(cell) == len(questions_by_type[qtype]):
                write_jsonl(directory / f"{method}__{qtype}.jsonl", cell)
        if len(traces) != len(pending):
            raise RuntimeError("Unexpected retrieval call count")

    cell_scores, overall = summarize(cells, args.retrieve_only, official)
    summary = {
        "split": args.split, "domain": args.domain, "local_judge": not args.retrieve_only,
        "cells": cell_scores, "overall": overall, "e5_cache_id": cache_id,
        "reply_graph": dict(structured.graph.stats) if structured else None,
        "setup_seconds": setup_seconds, "wall_seconds": perf_counter() - started,
        "peak_cuda_allocated_bytes": torch.cuda.max_memory_allocated(),
    }
    write_json(directory / "summary.json", summary)
    print(json.dumps(overall, indent=2), flush=True)
    print(f"Results: {directory}", flush=True)


if __name__ == "__main__":
    main()
