"""Reuse exact, already evaluated prompts from verified comparison runs."""

import json

from nlp12_local.prepare_splits import read_jsonl

from .batch_qa import make_agent_prompt, make_judge_prompt

PRIOR_QA_TEMPLATE_SOURCES = {
    "168259ad3674dc1dcd3d5f93aed284063d70fbe0bd68c116df3957bff28160dc",
    "a35b5bf7c62d95848061553683eb12b3943219e7005d011476889babee617a08",
}


def verify_legacy_analysis(prior, config, directory):
    if config["split"] != "analysis" or config["qa_batch_size"] != 1 or prior.get("adapter_version") != "1.0.0":
        raise ValueError(f"Part 1 replay requires single-question analysis with the original adapter at {directory}")
    model = config["models"]
    generation = {name: value for name, value in model["generation"].items() if name != "precision"}
    expected = {**model, "generation": generation}
    if model["generation"]["precision"] != "bfloat16":
        raise ValueError("Part 1 replay requires the original Qwen precision")
    for key, value in expected.items():
        if prior.get(key) != value:
            raise ValueError(f"Part 1 replay model mismatch for {key} at {directory}")
    adapter_sources = {
        path: digest for path, digest in config["sources"].items() if path.startswith("nlp12_local/")
    }
    if prior.get("adapter_sources") != adapter_sources:
        raise ValueError(f"Part 1 replay adapter differs at {directory}")
    if prior.get("judge") != "Qwen3-8B local; same checkpoint as answer model; independent stateless calls":
        raise ValueError(f"Part 1 replay requires the original local judge at {directory}")
    for key in ("seed", "python", "device", "cuda_runtime"):
        if prior.get(key) != config[key]:
            raise ValueError(f"Part 1 replay environment differs for {key} at {directory}")


def prime_qwen(qwen, directories, config, questions, agent_system, judge_system):
    for directory in directories:
        prior = json.loads((directory / "run_config.json").read_text(encoding="utf-8"))
        if prior.get("retrieval_only") or not (directory / "summary.json").is_file():
            raise ValueError(f"Replay requires a completed QA run at {directory}")
        for key in ("domain", "split", "upstream", "split_manifest_sha256", "conversation_sha256", "top_k"):
            if prior[key] != config[key]:
                raise ValueError(f"Replay mismatch for {key} at {directory}")
        legacy = "models" not in prior
        if legacy:
            verify_legacy_analysis(prior, config, directory)
        else:
            for key in ("models", "qa_batch_size"):
                if prior[key] != config[key]:
                    raise ValueError(f"Replay mismatch for {key} at {directory}")
            if prior["sources"]["nlp12_part3/runtime.py"] != config["sources"]["nlp12_part3/runtime.py"]:
                raise ValueError(f"Replay model implementation differs at {directory}")
            prompt_source = prior["sources"]["nlp12_part3/batch_qa.py"]
            if prompt_source not in PRIOR_QA_TEMPLATE_SOURCES | {config["sources"]["nlp12_part3/batch_qa.py"]}:
                raise ValueError(f"Replay prompt implementation differs at {directory}")
        before = len(qwen.completed_prompts)
        for path in sorted(directory.glob("*.jsonl")):
            for row in read_jsonl(path):
                question = questions.get(row["question_id"])
                if question is None:
                    continue
                if (row["query"], row["asking_user_id"], row["reference_answer"]) != (
                    question["question"], question.get("asking_user_id") or "", question["answer"],
                ):
                    raise ValueError(f"Replay question or reference mismatch in {path}")
                prompt = make_agent_prompt(row["query"], row["asking_user_id"], row["retrieved_docs"])
                judge = make_judge_prompt(row["query"], row["reference_answer"], row["agent_answer"])
                answer_text = f'{row["agent_reasoning"]}\nFinal: {row["agent_answer"]}'
                judge_text = f'{row["judge_reasoning"]}\nFinal: {row["judge_answer"]}'
                if legacy:
                    unmeasured = {
                        "input_tokens": None, "generated_tokens": None, "finish_reason": None,
                        "seconds": 0.0, "batch_size": 1, "archived_run": directory.parent.name,
                    }
                    measurements = {"answer": unmeasured, "judge": unmeasured}
                else:
                    measurements = row["model_calls"]
                qwen.completed_prompts.setdefault((agent_system, prompt, 512), (answer_text, measurements["answer"]))
                qwen.completed_prompts.setdefault((judge_system, judge, 256), (judge_text, measurements["judge"]))
        print(f"Replayed {len(qwen.completed_prompts) - before} exact prompts from {directory}", flush=True)
