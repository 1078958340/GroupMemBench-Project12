"""Run the frozen Part 3 comparison on the test or analysis split."""

import argparse
import fcntl
import hashlib
import importlib.metadata
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
FROZEN = ROOT / "part3/frozen/hybrid_scope_budget_topic_v57"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(path, expected):
    if checksum(path) != expected:
        raise ValueError(f"Frozen checksum differs for {path}")


def evaluation_plan(protocol, model_paths, split):
    for entry in (FROZEN / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, relative = entry.split(maxsplit=1)
        verify(FROZEN / relative, digest)
    split_root = ROOT / "splits/nlp12_v1"
    verify(split_root / "manifest.json", protocol["split_manifest_sha256"])
    files = {name: item for name, item in read_json(split_root / "manifest.json")["files"].items()
             if name.startswith(f"{split}/")}
    count = 43 if split == "test" else 256
    if len(files) != 12 or sum(item["count"] for item in files.values()) != count:
        raise ValueError(f"Expected the official {count}-question {split} split")
    for relative, item in files.items():
        verify(split_root / relative, item["sha256"])
    for relative, digest in protocol["conversation_sha256"].items():
        verify(ROOT / relative, digest)
    for name, version in protocol["models"]["versions"].items():
        if importlib.metadata.version(name) != version:
            raise ValueError(f"Frozen dependency version differs for {name}")
    for role, files_by_hash in protocol["model_artifact_sha256"].items():
        model = model_paths[role]
        for relative, digest in files_by_hash.items():
            verify(model / relative, digest)
    return {
        **protocol["analysis"],
        "split": split,
        "question_count": count,
        "split_files": files,
        "frozen_sources_sha256": checksum(FROZEN / "SHA256SUMS"),
    }


def run_to_log(command, cwd, path):
    with path.open("a", encoding="utf-8") as log, subprocess.Popen(
        command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace", bufsize=1,
    ) as process:
        for line in process.stdout:
            print(line, end="", flush=True)
            log.write(line)
            log.flush()
        status = process.wait()
        if status:
            raise subprocess.CalledProcessError(status, command)


def run_arms(output, plan, model_paths):
    (ROOT / "stores").mkdir(exist_ok=True)
    with TemporaryDirectory(prefix=".work-", dir=output) as work:
        stage = Path(work)
        shutil.copytree(FROZEN / "source", stage, dirs_exist_ok=True)
        for directory in ("data", "questions", "stores"):
            (stage / directory).symlink_to(ROOT / directory, target_is_directory=True)
        split = stage / "splits/nlp12_v1"
        split.mkdir(parents=True)
        split_name = plan["split"]
        (split / "manifest.json").symlink_to(ROOT / "splits/nlp12_v1/manifest.json")
        (split / split_name).symlink_to(ROOT / "splits/nlp12_v1" / split_name, target_is_directory=True)
        for domain in plan["domains"]:
            for method in plan["methods"]:
                destination = output / "arms" / method / domain
                if destination.is_dir() and (destination / "summary.json").is_file():
                    print(f"Completed job in this run: {domain}/{method}", flush=True)
                    continue
                command = [
                    sys.executable, "-B", "-u", "-m", "nlp12_part3.run",
                    "--domain", domain, "--split", split_name, "--methods", method,
                    "--config", str(FROZEN / "retrieval.json"), "--run-id", method,
                    "--qa-batch-size", str(plan["qa_batch_size"]),
                    "--qwen-path", str(model_paths["qwen"]), "--e5-path", str(model_paths["e5"]),
                ]
                run_to_log(command, stage, output / "logs" / f"{domain}_{method}.log")
                destination.parent.mkdir(parents=True, exist_ok=True)
                (stage / "results/nlp12" / method / domain).rename(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("--split", choices=("analysis", "test"), default="test")
    parser.add_argument("--models-dir", type=Path, help="Directory containing the verified Qwen3-8B and e5-base-v2 checkpoints")
    parser.add_argument("--archived-scope-query", action="store_true", help="Run only the post-hoc, pre-existing 52/128 method")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.run_id):
        parser.error("Run ID must use letters, digits, underscores or hyphens")
    protocol = read_json(FROZEN / "protocol.json")
    model_paths = {role: Path(protocol["models"][f"{role}_path"]) for role in ("qwen", "e5")}
    if args.models_dir:
        model_paths = {role: (args.models_dir / path.name).resolve() for role, path in model_paths.items()}
    plan = evaluation_plan(protocol, model_paths, args.split)
    if args.archived_scope_query:
        plan.update(methods=["hybrid_scope_query"], comparison="post-hoc archived 52/128 scope-query policy")
    output = ROOT / "results/nlp12" / args.run_id
    (output / "logs").mkdir(parents=True, exist_ok=True)
    with (output / ".run.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        plan_path = output / f"{args.split}_plan.json"
        if plan_path.exists() and read_json(plan_path) != plan:
            raise ValueError("Existing run uses a different protocol. Use a new run ID.")
        for source, filename in (("protocol.json", "protocol.json"), ("SHA256SUMS", "frozen_sources.sha256")):
            saved = output / filename
            if saved.is_file() and saved.read_bytes() != (FROZEN / source).read_bytes():
                raise ValueError(f"Existing run has different provenance for {filename}")
            shutil.copyfile(FROZEN / source, saved)
        plan_path.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
        print(f"Verified frozen sources, the {plan['question_count']}-question {args.split} split and model artifacts.",
              flush=True)
        run_arms(output, plan, model_paths)
    print(f"Results: {output}")


if __name__ == "__main__":
    main()
