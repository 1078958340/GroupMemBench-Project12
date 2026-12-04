"""Run official GroupMemBench QA/evaluation with local Qwen and E5 models."""

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import re
import subprocess
import sys
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

from .prepare_splits import DOMAINS, QTYPES, ROOT, read_jsonl, sha256


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def verify_upstream():
    reference = json.loads((Path(__file__).parent / "upstream_reference.json").read_text(encoding="utf-8"))
    observed = {}
    for relative, expected in reference.items():
        path = ROOT / relative
        if not path.is_file():
            raise RuntimeError(f"Run from an extracted GroupMemBench repository; missing {relative}")
        # ZIP extraction/editors may normalize line endings; ignore only that difference.
        digest = hashlib.sha256(path.read_text(encoding="utf-8").replace("\r\n", "\n").encode("utf-8")).hexdigest()
        if digest != expected:
            raise RuntimeError(f"Upstream file differs from the reviewed version: {relative}. Preserve it and report this message.")
        observed[relative] = digest
    return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--domain", choices=DOMAINS, default="Finance")
    parser.add_argument("--method", choices=("bm25", "dense", "both"), default="both")
    parser.add_argument("--split", choices=("dev", "analysis", "test"), default="dev")
    parser.add_argument("--per-type", type=int, default=2, help="Questions per category; 0 means all questions in this split.")
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--max-input-tokens", type=int, default=16384)
    parser.add_argument("--run-id", default="smoke_finance_v1")
    parser.add_argument("--qwen-path", type=Path, default=Path.home() / "models/Qwen3-8B")
    parser.add_argument("--e5-path", type=Path, default=Path.home() / "models/e5-base-v2")
    args = parser.parse_args()
    if args.per_type < 0 or args.top_k < 1 or args.batch_size < 1 or args.max_input_tokens < 1:
        parser.error("per-type must be >=0; top-k, batch-size and max-input-tokens must be positive")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.run_id):
        parser.error("run-id may contain letters, numbers, underscores and hyphens only")
    os.chdir(ROOT)
    upstream = verify_upstream()

    import numpy as np
    import torch
    from rank_bm25 import BM25Okapi
    from baselines.bm25.eval_benchmark import tokenize
    from baselines.rag_common import eval_lib as official
    from .local_models import E5Embedder, LocalQwen

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is unavailable; activate /home/user/nlp12 first.")
    torch.manual_seed(42)
    np.random.seed(42)
    versions = {name: importlib.metadata.version(name) for name in (
        "torch", "transformers", "accelerate", "huggingface-hub", "tokenizers", "numpy", "rank-bm25")}

    split_root = ROOT / "splits/nlp12_v1"
    manifest_path = split_root / "manifest.json"
    if not manifest_path.is_file():
        raise RuntimeError("First run: python -m nlp12_local.prepare_splits")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    questions_by_type = {}
    for qtype in QTYPES:
        source = ROOT / "questions" / args.domain / f"{qtype}.jsonl"
        if sha256(source) != manifest["config"]["sources"][f"{args.domain}/{qtype}"]:
            raise RuntimeError(f"Source questions changed: {source}")
        relative = f"{args.split}/{args.domain}/{qtype}.jsonl"
        path = split_root / relative
        if sha256(path) != manifest["files"][relative]["sha256"]:
            raise RuntimeError(f"Frozen split changed: {path}")
        rows = read_jsonl(path)
        questions_by_type[qtype] = rows[:args.per_type] if args.per_type else rows

    conversation = ROOT / "data/final" / args.domain / f"synthetic_domain_channels_rolevariants_{args.domain}.json"
    messages = official.load_conversation_messages(str(conversation))
    if not messages:
        raise RuntimeError("Conversation contains no messages.")
    texts = [official.message_index_text(message) or " " for message in messages]
    methods = ["bm25", "dense"] if args.method == "both" else [args.method]
    selected_ids = {qtype: [str(row["id"]) for row in rows] for qtype, rows in questions_by_type.items()}
    e5_weights = args.e5_path / "model.safetensors"
    qwen_index = args.qwen_path / "model.safetensors.index.json"
    qwen_weight_map = json.loads(qwen_index.read_text(encoding="utf-8"))["weight_map"]
    def weight_stats(folder, names):
        return {name: {"bytes": (folder / name).stat().st_size, "mtime_ns": (folder / name).stat().st_mtime_ns} for name in sorted(set(names))}
    config = {
        "adapter_version": "1.0.0", "domain": args.domain, "methods": methods, "split": args.split,
        "selected_question_ids": selected_ids, "split_manifest_sha256": sha256(manifest_path),
        "conversation_sha256": sha256(conversation), "top_k": args.top_k, "seed": 42,
        "qwen_path": str(args.qwen_path.resolve()), "e5_path": str(args.e5_path.resolve()),
        "qwen_config_sha256": sha256(args.qwen_path / "config.json"),
        "qwen_weights": weight_stats(args.qwen_path, qwen_weight_map.values()),
        "e5_config_sha256": sha256(args.e5_path / "config.json"),
        "e5_weights": weight_stats(args.e5_path, [e5_weights.name]),
        "declared_model_revisions": {"Qwen/Qwen3-8B": "b968826d9c46dd6066d109eabc6255188de91218", "intfloat/e5-base-v2": "f52bf8ec8c7124536f0efb74aca902b2995e5bcd"},
        "generation": {"thinking": False, "do_sample": False, "agent_max_new_tokens": 512, "judge_max_new_tokens": 256, "max_input_tokens": args.max_input_tokens},
        "embedding": {"dimension": 768, "max_length": 512, "pooling": "masked_mean", "normalized": True, "batch_size": args.batch_size, "prefixes": ["query: ", "passage: "]},
        "judge": "Qwen3-8B local; same checkpoint as answer model; independent stateless calls",
        "upstream": upstream, "versions": versions, "python": platform.python_version(),
        "device": torch.cuda.get_device_name(0), "cuda_runtime": torch.version.cuda,
        "adapter_sources": {"nlp12_local/" + p.name: sha256(p) for p in sorted(Path(__file__).parent.glob("*.py"))},
    }
    out_root = ROOT / "results/nlp12" / args.run_id / args.domain
    config_path = out_root / "run_config.json"
    if config_path.exists():
        if json.loads(config_path.read_text(encoding="utf-8")) != config:
            raise RuntimeError("This run-id already has a different configuration. Use a new run-id.")
        print("Matching run configuration found; completed cells will be verified and reused.")
    else:
        write_json(config_path, config)
    (out_root / "environment.txt").write_text(subprocess.check_output([sys.executable, "-m", "pip", "freeze"], text=True), encoding="utf-8")
    print(f"[{args.domain}] {len(messages)} messages; {sum(map(len, questions_by_type.values()))} {args.split} questions per method", flush=True)

    qwen = None
    e5 = None
    # Reuse the official prompt assembly, answer parsing and judge evaluation.
    def local_call_chat(client, model, system_prompt, user_prompt, max_tokens):
        return client.chat(system_prompt, user_prompt, max_tokens)
    official.call_chat = local_call_chat
    agent_system = official.read_text("prompts/hipporag_agent_system.txt")
    judge_system = official.read_text("prompts/hipporag_judge_system.txt")
    cell_summaries = []

    for method in methods:
        retriever = None
        for qtype, questions in questions_by_type.items():
            if not questions:
                continue
            destination = out_root / f"{method}__{qtype}.jsonl"
            if destination.exists():
                records = read_jsonl(destination)
                if [str(row.get("question_id")) for row in records] != [str(row["id"]) for row in questions]:
                    raise RuntimeError(f"Existing result IDs/count differ: {destination}")
                print(f"Reusing {destination.name}")
            else:
                if retriever is None:
                    if method == "bm25":
                        bm25 = BM25Okapi([tokenize(text) for text in texts])
                        def retrieve(query, k):
                            tokens = tokenize(query)
                            if not tokens:
                                return []
                            scores = bm25.get_scores(tokens)
                            return sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:k]
                        retriever = retrieve
                    else:
                        if e5 is None:
                            print("Loading local E5-base-v2...", flush=True)
                            e5 = E5Embedder(args.e5_path, args.batch_size)
                        cache_config = {"conversation": config["conversation_sha256"], "model_config": config["e5_config_sha256"], "weights": config["e5_weights"], "embedding": config["embedding"], "versions": versions}
                        cache_id = hashlib.sha256(json.dumps(cache_config, sort_keys=True).encode()).hexdigest()[:20]
                        cache_dir = ROOT / "stores/nlp12" / args.domain / cache_id
                        cache_dir.mkdir(parents=True, exist_ok=True)
                        matrix_path = cache_dir / "embeddings.npy"
                        cache_manifest = cache_dir / "manifest.json"
                        if matrix_path.exists() and cache_manifest.exists():
                            cached = json.loads(cache_manifest.read_text(encoding="utf-8"))
                            if cached["config"] != cache_config or cached["sha256"] != sha256(matrix_path):
                                raise RuntimeError("Embedding cache verification failed. Preserve this cache and inspect it.")
                            matrix = np.load(matrix_path, allow_pickle=False)
                            print("Reusing E5 passage embeddings", flush=True)
                        else:
                            matrix = e5.encode(texts, "passage")
                            temporary = cache_dir / "embeddings.tmp.npy"
                            np.save(temporary, matrix)
                            temporary.replace(matrix_path)
                            write_json(cache_manifest, {"config": cache_config, "sha256": sha256(matrix_path)})
                        if matrix.shape != (len(messages), 768) or not np.isfinite(matrix).all():
                            raise RuntimeError("Invalid cached E5 embedding matrix")
                        def retrieve(query, k):
                            vector = e5.encode([query], "query")[0]
                            return [int(i) for i in np.argsort(-(matrix @ vector), kind="stable")[:k]]
                        retriever = retrieve
                if qwen is None:
                    print("Loading local Qwen3-8B for answering and judging...", flush=True)
                    qwen = LocalQwen(args.qwen_path, args.max_input_tokens)
                traces = []
                def traced_retrieve(query, k):
                    indices = retriever(query, k)
                    traces.append(indices)
                    return indices
                partial = destination.with_suffix(".partial.jsonl")
                print(f"\nRunning {method} / {qtype} / {len(questions)} questions", flush=True)
                official.run_qa(
                    questions=questions, messages=messages, retrieve=traced_retrieve, top_k=args.top_k,
                    client=qwen, agent_model="Qwen3-8B", judge_model="Qwen3-8B",
                    agent_system=agent_system, judge_system=judge_system, output_jsonl=str(partial),
                )
                records = read_jsonl(partial)
                if len(records) != len(questions) or len(traces) != len(questions):
                    raise RuntimeError("QA output and question counts differ")
                for row, question, indices in zip(records, questions, traces):
                    row.update(question_id=question["id"], domain=args.domain, qtype=qtype, split=args.split,
                               method=method, reference_answer=question.get("answer", ""),
                               retrieved_message_ids=[messages[i].get("msg_node") for i in indices])
                temporary = destination.with_name(destination.name + ".tmp")
                temporary.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records), encoding="utf-8")
                temporary.replace(destination)
                partial.unlink()
            judgments = [official.parse_judgment(row["judge_answer"]) for row in records]
            cell_summaries.append({"method": method, "qtype": qtype, "total": len(records), "correct": sum(value is True for value in judgments), "unclear": sum(value is None for value in judgments)})

    overall = {}
    for method in methods:
        cells = [cell for cell in cell_summaries if cell["method"] == method]
        total = sum(cell["total"] for cell in cells)
        correct = sum(cell["correct"] for cell in cells)
        overall[method] = {"correct": correct, "total": total, "accuracy": correct / total if total else 0.0, "unclear": sum(cell["unclear"] for cell in cells)}
    write_json(out_root / "summary.json", {"split": args.split, "local_judge": True, "cells": cell_summaries, "overall": overall})
    print("\nLocal Qwen judge scores:", json.dumps(overall, indent=2))
    print("Results:", out_root)


if __name__ == "__main__":
    main()
