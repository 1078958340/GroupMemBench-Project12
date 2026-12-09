# Reproduce Project 12

## Read the submitted results on any machine

Python 3.11 or newer can replay the original archived evidence and model outputs without weights or API credentials.

```bash
python -B -m part4.demo
python -B -m part4.demo --split test
```

Each Part's README links to its results. Part 3 formal run directories contain the per-method `arms/`, raw logs, verified score summaries and the frozen protocol. Inputs shared by the methods are in `data/`, `questions/` and `splits/nlp12_v1/`.

To check archived comparisons on a CPU, install the three packages needed by the tests and the upstream loader. The commands below check the original messages, the frozen settings and the question-level comparisons. They regenerate summary tables from saved judgments.

```bash
python -m pip install numpy==2.2.6 openai==3.60.0 tqdm==4.70.0
python -B -m unittest discover -s nlp12_local/tests
python -B -m unittest discover -s nlp12_part3/tests
python -B -m part3.summarize_final_analysis part3/results/part3_final57_analysis_20261203_v1
python -B -m part3.summarize_final_analysis part3/results/part3_final57_test_20261204_v1 --split test
python -B -m part4.summarize_archived52 part3/results/part3_posthoc_scope52_test_20261204_v1 part3/results/part3_final57_test_20261204_v1
```

The [Part 4 build instructions](../part4/README.md#rebuild-the-pdfs) regenerate the report and poster from the repository's records and bundled course style.

## Linux GPU environment

The submitted runs use Python 3.11.18, RTX A6000, PyTorch 2.9.1 with CUDA 12.8 and the versions in [requirements.txt](../requirements.txt). Create the environment from the repository root.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install torch==2.9.1 --index-url https://download.pytorch.org/whl/cu128
python -m pip install -r requirements.txt
```

Fetch the two pinned checkpoints. The setup compares every downloaded file with the SHA-256 in the [frozen protocol](../part3/frozen/hybrid_scope_budget_topic_v57/protocol.json).

```bash
python - <<'PY'
import hashlib
import json
from pathlib import Path
from huggingface_hub import snapshot_download

record = json.loads(Path("part3/frozen/hybrid_scope_budget_topic_v57/protocol.json").read_text())
models_dir = Path.home() / "models"
pins = {
    "qwen": ("Qwen/Qwen3-8B", "b968826d9c46dd6066d109eabc6255188de91218"),
    "e5": ("intfloat/e5-base-v2", "f52bf8ec8c7124536f0efb74aca902b2995e5bcd"),
}
for role, (repo, revision) in pins.items():
    checksums = record["model_artifact_sha256"][role]
    target = models_dir / repo.rsplit("/", 1)[1]
    snapshot_download(repo_id=repo, revision=revision, local_dir=target, allow_patterns=list(checksums))
    for name, expected in checksums.items():
        with (target / name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError(f"Unexpected model file {target / name}")
    print(f"Verified {repo} at {target}")
PY
```

Verify the frozen snapshot from the repository root.

```bash
(cd part3/frozen/hybrid_scope_budget_topic_v57 && sha256sum -c SHA256SUMS)
```

## Rerun the frozen comparisons

Use new IDs for fresh evaluations. Each method and domain use an independent process. The runner stages the frozen sources and verifies the original checkpoints before calling the QA pipeline. E5 passage vectors are cached by corpus and model fingerprint. QA and judge calls start fresh in each job.

```bash
tag=$(date +%Y%m%d_%H%M%S)
analysis_id=analysis_repro_$tag
test_id=test_repro_$tag
scope52_id=scope52_posthoc_repro_$tag

python -B -u -m part4.run_test "$analysis_id" --split analysis --models-dir "$HOME/models"
python -B -m part3.summarize_final_analysis "results/nlp12/$analysis_id"
python -B -m part3.metadata_audit "results/nlp12/$analysis_id"

python -B -u -m part4.run_test "$test_id" --models-dir "$HOME/models"
python -B -m part3.summarize_final_analysis "results/nlp12/$test_id" --split test

python -B -u -m part4.run_test "$scope52_id" --models-dir "$HOME/models" --archived-scope-query
python -B -m part4.summarize_archived52 "results/nlp12/$scope52_id" "results/nlp12/$test_id"
```

The 52/128 archive is a supplemental comparison added after the formal scores were observed. Development routes, selection results and their exact original command lines are indexed in [Part 3 experiments](../part3/EXPERIMENTS.md). Part 1 commands are in its [baseline README](../part1/README.md).

The default output root `results/nlp12/` is for new runs. The committed `part1/results/` and `part3/results/` contain the complete submitted records. The `stores/` passage cache and `models/` checkpoints are generated or downloaded from the documented inputs.
