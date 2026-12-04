"""Verify a frozen three-method evaluation and report paired accuracy and resources."""

import argparse
import json
import math
from pathlib import Path
from statistics import mean

from baselines.rag_common import eval_lib as official
from nlp12_local.prepare_splits import DOMAINS, QTYPES, ROOT, read_jsonl, sha256
from nlp12_local.run_baselines import verify_upstream

from .summarize import read_run
from .summarize_event_evidence import matches

METHODS = ("bm25", "dense", "hybrid_scope_budget_topic")
LABELS = ("BM25", "Dense", "57 version")
FINAL = METHODS[-1]
FREEZE = ROOT / "part3/frozen/hybrid_scope_budget_topic_v57"
SUPPORT = ROOT / "part3/configs/final_analysis_support.json"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_results(directory, split="analysis"):
    for local, saved in (("protocol.json", "protocol.json"), ("SHA256SUMS", "frozen_sources.sha256")):
        if (FREEZE / local).read_bytes() != (directory / saved).read_bytes():
            raise ValueError(f"Result provenance differs for {saved}")
    protocol = read_json(directory / "protocol.json")
    if verify_upstream() != protocol["upstream_sha256"]:
        raise ValueError("The local official formatter and judge parser differ from the frozen version")
    plan = protocol["analysis"]
    if split == "test":
        manifest = read_json(ROOT / "splits/nlp12_v1/manifest.json")
        files = {name: item for name, item in manifest["files"].items() if name.startswith("test/")}
        plan = {
            **plan, "split": "test", "question_count": 43, "split_files": files,
            "frozen_sources_sha256": sha256(FREEZE / "SHA256SUMS"),
        }
        if read_json(directory / "test_plan.json") != plan:
            raise ValueError("Test plan differs from the frozen protocol and split")
    if plan["split"] != split or tuple(plan["methods"]) != METHODS or tuple(plan["domains"]) != DOMAINS:
        raise ValueError("Methods, split or domains differ from the frozen protocol")
    for relative, expected in plan["split_files"].items():
        if sha256(ROOT / "splits/nlp12_v1" / relative) != expected["sha256"]:
            raise ValueError(f"Split file differs at {relative}")

    retrieval_config = read_json(FREEZE / "retrieval.json")
    corpus_formats = {}
    askers = {}
    for domain in DOMAINS:
        corpus = f"data/final/{domain}/synthetic_domain_channels_rolevariants_{domain}.json"
        if sha256(ROOT / corpus) != protocol["conversation_sha256"][corpus]:
            raise ValueError(f"Conversation corpus differs at {corpus}")
        corpus_formats[domain] = {
            msg["msg_node"]: official.format_retrieved_message(msg)
            for msg in official.load_conversation_messages(str(ROOT / corpus))
        }
        for qtype in QTYPES:
            path = ROOT / "splits/nlp12_v1" / split / domain / f"{qtype}.jsonl"
            askers.update({(domain, qtype, q["id"]): q.get("asking_user_id") or "" for q in read_jsonl(path)})

    verdicts = {}
    rows = {}
    summaries = {}
    reference_configs = {}
    environments = set()
    for method in METHODS:
        arm = directory / "arms" / method
        scored = read_run(arm, split)
        if tuple(scored) != (method,):
            raise ValueError(f"Expected an isolated run of {method}")
        verdicts[method] = scored[method]
        for domain in DOMAINS:
            cell = arm / domain
            run = read_json(cell / "run_config.json")
            summaries[method, domain] = read_json(cell / "summary.json")
            corpus = f"data/final/{domain}/synthetic_domain_channels_rolevariants_{domain}.json"
            expected = {
                "domain": domain,
                "split": split,
                "retrieval_only": False,
                "reused_runs": [],
                "qa_batch_size": plan["qa_batch_size"],
                "top_k": plan["top_k"],
                "seed": plan["seed"],
                "retrieval": retrieval_config,
                "split_manifest_sha256": protocol["split_manifest_sha256"],
                "conversation_sha256": protocol["conversation_sha256"][corpus],
                "upstream": protocol["upstream_sha256"],
                "sources": protocol["dev_source_sha256"],
            }
            for name, value in expected.items():
                if run[name] != value:
                    raise ValueError(f"Frozen run differs for {name} at {cell}")
            for name in ("qwen_config_sha256", "e5_config_sha256", "generation", "embedding", "versions"):
                if run["models"][name] != protocol["models"][name]:
                    raise ValueError(f"Frozen models differ for {name} at {cell}")
            comparable = {name: value for name, value in run.items() if name != "methods"}
            if reference_configs.setdefault(domain, comparable) != comparable:
                raise ValueError(f"Settings differ between methods at {cell}")
            environments.add(tuple(run[name] for name in ("python", "device", "cuda_runtime")))

            original = corpus_formats[domain]
            for qtype in QTYPES:
                if not plan["split_files"][f"{split}/{domain}/{qtype}.jsonl"]["count"]:
                    continue
                for row in read_jsonl(cell / f"{method}__{qtype}.jsonl"):
                    key = domain, qtype, row["question_id"]
                    if (row["method"], row["domain"], row["qtype"], row["split"]) != (method, domain, qtype, split):
                        raise ValueError(f"Invalid row metadata at {cell}, {key}")
                    if row["asking_user_id"] != askers[key]:
                        raise ValueError(f"Question asker differs from the frozen split at {cell}, {key}")
                    if row["retrieved_docs"] != [original[mid] for mid in row["retrieved_message_ids"]]:
                        raise ValueError(f"QA did not receive the original formatted messages at {cell}, {key}")
                    if not all(isinstance(c["input_tokens"], int) and c["input_tokens"] > 0
                               for c in row["model_calls"].values()):
                        raise ValueError(f"Missing measured prompt length at {cell}, {key}")
                    times = (row["retrieval_seconds"], row["retrieval"].get("query_embedding_seconds", 0))
                    if any(not math.isfinite(t) or t < 0 for t in times) or (method != "bm25" and times[1] <= 0):
                        raise ValueError(f"Missing measured retrieval time at {cell}, {key}")
                    rows.setdefault(key, {})[method] = row

    if len(environments) != 1:
        raise ValueError("Resource measurements span different Python or CUDA environments")
    if rows.keys() != askers.keys() or len(rows) != plan["question_count"] or any(
        tuple(pair) != METHODS for pair in rows.values()
    ):
        raise ValueError("Missing a method or question in the paired evaluation")
    for key, pair in rows.items():
        bm25 = pair["bm25"]["retrieved_message_ids"]
        final = pair[FINAL]["retrieved_message_ids"]
        if pair[FINAL]["retrieval"]["baseline_message_ids"] != bm25 or final[:5] != bm25[:5]:
            raise ValueError(f"The final method's BM25 anchors differ at {key}")
        if len(set(final) - set(bm25)) > 3:
            raise ValueError(f"The final method exceeded its replacement budget at {key}")
    return rows, verdicts, summaries


def accuracy_report(directory, rows, verdicts, summaries, split="analysis"):
    lines = [f"# Frozen Part 3 {split} comparison", "",
             f"Verified {len(rows)} paired {split} questions and {len(rows) * len(METHODS)} QA inputs.",
             "Each input comprises ten unique, original formatted messages.", "",
             "| Question type | " + " | ".join(LABELS) + " |",
             "| --- | ---: | ---: | ---: |"]
    for qtype in (*QTYPES, "overall"):
        keys = [key for key in rows if qtype in (key[1], "overall")]
        correct = [sum(verdicts[method][key] for key in keys) for method in METHODS]
        cells = [f"{n}/{len(keys)} ({n / len(keys):.2%})" if keys else "—" for n in correct]
        lines.append(f"| {qtype} | " + " | ".join(cells) + " |")
    lines += ["", "## Paired changes", "",
              "| 57 version vs. | Wrong → correct | Correct → wrong | Evidence set changed | Order only |"
              " Same ordered evidence with a changed verdict |",
              "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for reference, label in zip(METHODS[:-1], LABELS[:-1], strict=True):
        old, new = verdicts[reference], verdicts[FINAL]
        wins = sum(new[key] and not old[key] for key in rows)
        losses = sum(old[key] and not new[key] for key in rows)
        evidence = [(pair[reference]["retrieved_message_ids"], pair[FINAL]["retrieved_message_ids"])
                    for pair in rows.values()]
        changed = sum(set(a) != set(b) for a, b in evidence)
        order_only = sum(a != b and set(a) == set(b) for a, b in evidence)
        same_evidence_flip = sum(a == b and old[key] != new[key]
                                 for key, (a, b) in zip(rows, evidence, strict=True))
        lines.append(f"| {label} | {wins} | {losses} | {changed} | {order_only} | {same_evidence_flip} |")
    lines += ["", "[Every changed verdict](paired_flips.md)"]
    if (directory / "manual_review.md").is_file():
        lines.append("[Manual review of representative cases](manual_review.md)")
    if split == "analysis":
        lines += support_report(rows)
    device = read_json(directory / "arms/bm25/Finance/run_config.json")["device"]
    lines += ["", "## Resource measurements", "", f"Device for all runs: {device}.", "",
              "Retrieval includes per-question ranking and E5 query encoding, where applicable. Input token means "
              "exclude padding. Peak VRAM is PyTorch allocated memory, taking the larger individual domain run.", "",
              "| Method | Mean retrieval ms | Mean ranking and preparation ms | Mean query encoding ms | Mean answer input tokens |"
              " Mean judge input tokens | Peak allocated GiB | Reused answers / judgments | Unclear judgments |",
              "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for method, label in zip(METHODS, LABELS, strict=True):
        selected = [pair[method] for pair in rows.values()]
        ranking = mean(row["retrieval_seconds"] for row in selected) * 1000
        encoding = mean(row["retrieval"].get("query_embedding_seconds", 0) for row in selected) * 1000
        input_tokens = [mean(row["model_calls"][stage]["input_tokens"] for row in selected)
                        for stage in ("answer", "judge")]
        reuses = [sum(row["model_calls"][stage]["reused"] for row in selected) for stage in ("answer", "judge")]
        unclear = sum(official.parse_judgment(row["judge_answer"]) is None for row in selected)
        peak = max(summaries[method, domain]["peak_cuda_allocated_bytes"] for domain in DOMAINS) / 2**30
        lines.append(f"| {label} | {ranking + encoding:.3f} | {ranking:.3f} | {encoding:.3f} | "
                     f"{input_tokens[0]:.2f} | {input_tokens[1]:.2f} | {peak:.3f} | {reuses[0]} / {reuses[1]} | {unclear} |")
    lines += ["", "| Domain | Method | Peak allocated bytes | E5 passage cache | Setup seconds |",
              "| --- | --- | ---: | --- | ---: |"]
    for domain in DOMAINS:
        for method, label in zip(METHODS, LABELS, strict=True):
            summary = summaries[method, domain]
            cache = summary["e5_cache_id"]
            log = (directory / "logs" / f"{domain}_{method}.log").read_text(encoding="utf-8")
            reused = cache and f"Reusing verified E5 cache {cache}" in log
            status = f"`{cache}` ({'verified reuse' if reused else 'built'})" if cache else "—"
            lines.append(f"| {domain} | {label} | {summary['peak_cuda_allocated_bytes']} | {status} | "
                         f"{summary['setup_seconds']:.3f} |")
    return lines


def support_report(rows):
    labels = read_json(SUPPORT)
    if labels["split"] != "analysis":
        raise ValueError("The support sample must be from the analysis split")
    annotated = {(domain, qid): set(ids) for domain, cases in labels["cases"].items() for qid, ids in cases.items()}
    reviewed = {key: annotated[key[0], key[2]] for key in rows if (key[0], key[2]) in annotated}
    if len(reviewed) != len(annotated) or not all(reviewed.values()):
        raise ValueError("Some support annotations are empty or missing from the paired analysis")
    lines = ["", "## Previously documented support cases", "", labels["selection"], "",
             "A hit means at least one verified support message is in the top ten.",
             "The table covers this ten-question diagnostic sample.", "",
             "| Domain / question | " + " | ".join(LABELS) + " |", "| --- | --- | --- | --- |"]
    totals = dict.fromkeys(METHODS, 0)
    for key, ids in reviewed.items():
        rank_lists = [rows[key][method]["retrieved_message_ids"] for method in METHODS]
        for method, ranks in zip(METHODS, rank_lists, strict=True):
            totals[method] += bool(ids.intersection(ranks))
        lines.append(f"| {key[0]} `{key[2]}` | " + " | ".join(matches(ranks, ids) for ranks in rank_lists) + " |")
    lines.append("| **Questions hit** | " + " | ".join(f"{totals[m]}/{len(reviewed)}" for m in METHODS) + " |")
    return lines


def flip_report(rows, verdicts):
    lines = ["# Paired official judgment changes", "",
             "Rows appear when the 57 version differs from at least one baseline. Evidence differences are relative "
             "to BM25, followed by links to the original answers and scores.", "",
             "| Domain / question | BM25 | Dense | 57 version | 57 added vs. BM25 | 57 removed vs. BM25 | Raw records |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for key, pair in rows.items():
        scores = [verdicts[method][key] for method in METHODS]
        if len(set(scores)) == 1:
            continue
        old, final = [pair[method]["retrieved_message_ids"] for method in ("bm25", FINAL)]
        added = ", ".join(mid for mid in final if mid not in old) or "—"
        removed = ", ".join(mid for mid in old if mid not in final) or "—"
        score_labels = ["correct" if score else "wrong" for score in scores]
        domain, qtype, qid = key
        links = [f"[{label}](arms/{method}/{domain}/{method}__{qtype}.jsonl)"
                 for method, label in zip(METHODS, LABELS, strict=True)]
        lines.append(f"| {domain} `{qid}` | " + " | ".join(score_labels) +
                     f" | {added} | {removed} | " + " · ".join(links) + " |")
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--split", choices=("analysis", "test"), default="analysis")
    args = parser.parse_args()
    rows, verdicts, summaries = load_results(args.directory, args.split)
    report = accuracy_report(args.directory, rows, verdicts, summaries, args.split)
    (args.directory / "comparison.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    (args.directory / "paired_flips.md").write_text("\n".join(flip_report(rows, verdicts)) + "\n", encoding="utf-8")
    print("\n".join(report))


if __name__ == "__main__":
    main()
