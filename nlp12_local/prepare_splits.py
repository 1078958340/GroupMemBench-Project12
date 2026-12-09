"""Freeze question-level stratified splits; keep the conversation corpus intact."""

import argparse
import hashlib
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOMAINS = ("Finance", "Technology")
QTYPES = ("abstention", "knowledge_update", "multi_hop", "temporal", "term_ambiguity", "user_implicit")


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def assign_rows(rows, seed, domain, qtype):
    if len(rows) < 3:
        raise ValueError(f"Not enough questions to split: {domain}/{qtype}")
    ids = [str(row["id"]) for row in rows]
    if len(set(ids)) != len(ids):
        raise ValueError(f"Duplicate question IDs: {domain}/{qtype}")
    order = list(range(len(rows)))
    random.Random(f"nlp12-v1:{seed}:{domain}:{qtype}").shuffle(order)
    n_test = max(1, round(len(rows) * 0.10))
    n_dev = max(1, round(len(rows) * 0.30))
    if n_test + n_dev >= len(rows):
        n_dev = len(rows) - n_test - 1
    buckets = {"test": order[:n_test], "dev": order[n_test:n_test + n_dev], "analysis": order[n_test + n_dev:]}
    return {split: [dict(rows[i], _split=split, _domain=domain, _qtype=qtype) for i in indices]
            for split, indices in buckets.items()}


def prepare(root=ROOT, seed=42):
    root = Path(root)
    out_root = root / "splits" / "nlp12_v1"
    manifest_path = out_root / "manifest.json"
    sources = {f"{domain}/{qtype}": sha256(root / "questions" / domain / f"{qtype}.jsonl")
               for domain in DOMAINS for qtype in QTYPES}
    config = {"version": 1, "seed": seed, "unit": "question", "ratios": {"dev": .3, "test": .1, "analysis": .6}, "sources": sources}
    if manifest_path.exists():
        previous = json.loads(manifest_path.read_text(encoding="utf-8"))
        if previous["config"] != config:
            raise RuntimeError("Existing split manifest differs. Preserve it and inspect source/seed changes.")
        for rel, item in previous["files"].items():
            if not (out_root / rel).is_file() or sha256(out_root / rel) != item["sha256"]:
                raise RuntimeError(f"Frozen split was changed or removed: {rel}")
        print("Existing frozen splits verified.")
        return previous
    if out_root.exists() and any(out_root.rglob("*.jsonl")):
        raise RuntimeError("Found split files without a manifest. Inspect them before proceeding.")
    files = {}
    for domain in DOMAINS:
        for qtype in QTYPES:
            rows = read_jsonl(root / "questions" / domain / f"{qtype}.jsonl")
            buckets = assign_rows(rows, seed, domain, qtype)
            for split, subset in buckets.items():
                path = out_root / split / domain / f"{qtype}.jsonl"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in subset),
                                encoding="utf-8", newline="\n")
                files[path.relative_to(out_root).as_posix()] = {"count": len(subset), "sha256": sha256(path)}
    manifest = {"config": config, "files": files}
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8", newline="\n")
    print("Frozen question splits created; conversation histories stay complete.")
    return manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    manifest = prepare(seed=args.seed)
    for domain in DOMAINS:
        counts = {split: sum(item["count"] for rel, item in manifest["files"].items() if rel.startswith(f"{split}/{domain}/"))
                  for split in ("dev", "test", "analysis")}
        print(domain, counts)


if __name__ == "__main__":
    main()
