#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 || $# -gt 2 || ! "$1" =~ ^[A-Za-z0-9_-]+$ ]]; then
    printf 'Usage: bash %s RUN_ID [PROJECT_ROOT]\n' "$0" >&2
    exit 2
fi

run_id=$1
frozen_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
project=$(cd -- "${2:-$frozen_dir/../../..}" && pwd -P)
python=${NLP12_PYTHON:-/home/user/nlp12/bin/python}
result_dir="$project/results/nlp12/$run_id"

(cd -- "$frozen_dir" && sha256sum --check --strict --status SHA256SUMS)
mkdir -p -- "$result_dir/arms" "$result_dir/logs"
exec 9>"$result_dir/.run.lock"
flock --nonblock 9
if [[ -e "$result_dir/frozen_sources.sha256" ]]; then
    cmp -- "$frozen_dir/SHA256SUMS" "$result_dir/frozen_sources.sha256"
else
    cp -- "$frozen_dir/SHA256SUMS" "$result_dir/frozen_sources.sha256"
    cp -- "$frozen_dir/protocol.json" "$result_dir/protocol.json"
fi

work_root=$(mktemp -d "$result_dir/.work.XXXXXXXX")
trap 'rm -rf -- "$work_root"' EXIT
cp -a -- "$frozen_dir/source/." "$work_root"
ln -s -- "$project/data" "$project/questions" "$work_root/"
mkdir -p -- "$project/stores" "$work_root/splits/nlp12_v1"
ln -s -- "$project/stores" "$work_root/stores"
ln -s -- "$project/splits/nlp12_v1/manifest.json" "$project/splits/nlp12_v1/analysis" "$work_root/splits/nlp12_v1/"
cd -- "$work_root"

"$python" -B - "$frozen_dir/protocol.json" <<'PY'
import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path

from nlp12_part3.hybrid import SCOPE_POLICIES, TOPIC_RANK_LIMIT
from nlp12_part3.runtime import model_settings

def check(path, expected):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise RuntimeError(f"Frozen checksum differs for {path}")

protocol = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
policy = asdict(SCOPE_POLICIES[protocol["selected_method"]])
if {**policy, "topic_rank_limit": TOPIC_RANK_LIMIT} != protocol["retrieval_policy"]:
    raise RuntimeError("Frozen retrieval policy differs")
split_root = Path("splits/nlp12_v1")
check(split_root / "manifest.json", protocol["split_manifest_sha256"])
for relative, item in protocol["analysis"]["split_files"].items():
    check(split_root / relative, item["sha256"])
for relative, digest in protocol["conversation_sha256"].items():
    check(Path(relative), digest)
models = protocol["models"]
qwen_path, e5_path = (Path(models[f"{name}_path"]) for name in ("qwen", "e5"))
observed = model_settings(qwen_path, e5_path)
for key in ("generation", "embedding", "versions"):
    if observed[key] != models[key]:
        raise RuntimeError(f"Frozen model protocol differs for {key}")
for role, folder in (("qwen", qwen_path), ("e5", e5_path)):
    for relative, digest in protocol["model_artifact_sha256"][role].items():
        check(folder / relative, digest)
print("Verified frozen method, analysis split, corpora, model files and runtime settings.", flush=True)
PY

for domain in Finance Technology; do
    for method in bm25 dense hybrid_scope_budget_topic; do
        arm="$result_dir/arms/$method/$domain"
        if [[ -f "$arm/summary.json" && -f "$arm/run_config.json" ]]; then
            printf 'Using completed job %s/%s from this run\n' "$domain" "$method"
            continue
        fi
        mkdir -p -- "$(dirname -- "$arm")"
        "$python" -B -u -m nlp12_part3.run \
            --domain "$domain" --split analysis --methods "$method" \
            --config "$frozen_dir/retrieval.json" --qa-batch-size 16 --run-id "$method" \
            2>&1 | tee -a "$result_dir/logs/${domain}_${method}.log"
        mv -T -- "$work_root/results/nlp12/$method/$domain" "$arm"
    done
done

printf 'Results: %s\n' "$result_dir"
