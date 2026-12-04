"""Reuse the v1 model settings and passage embeddings."""

import hashlib
import importlib.metadata
import json
from time import perf_counter

import numpy as np
import torch

from nlp12_local.local_models import E5Embedder, LocalQwen
from nlp12_local.prepare_splits import ROOT, sha256
from nlp12_local.run_baselines import write_json

DEPENDENCIES = ("torch", "transformers", "accelerate", "huggingface-hub", "tokenizers", "numpy", "rank-bm25")
GENERATION = {
    "thinking": False, "do_sample": False, "precision": "bfloat16",
    "agent_max_new_tokens": 512, "judge_max_new_tokens": 256, "max_input_tokens": 16384,
}
EMBEDDING = {
    "dimension": 768, "max_length": 512, "pooling": "masked_mean",
    "normalized": True, "batch_size": 16, "prefixes": ["query: ", "passage: "],
}


def weight_stats(folder, names):
    result = {}
    for name in sorted(set(names)):
        stat = (folder / name).stat()
        result[name] = {"bytes": stat.st_size, "mtime_ns": stat.st_mtime_ns}
    return result


def model_settings(qwen_path, e5_path):
    index = json.loads((qwen_path / "model.safetensors.index.json").read_text(encoding="utf-8"))
    return {
        "qwen_path": str(qwen_path),
        "e5_path": str(e5_path),
        "qwen_config_sha256": sha256(qwen_path / "config.json"),
        "qwen_weights": weight_stats(qwen_path, index["weight_map"].values()),
        "e5_config_sha256": sha256(e5_path / "config.json"),
        "e5_weights": weight_stats(e5_path, ["model.safetensors"]),
        "generation": GENERATION,
        "embedding": EMBEDDING,
        "versions": {name: importlib.metadata.version(name) for name in DEPENDENCIES},
    }


def passage_embeddings(domain, texts, corpus_sha256, settings):
    e5 = E5Embedder(settings["e5_path"], EMBEDDING["batch_size"])
    cache_config = {
        "conversation": corpus_sha256,
        "model_config": settings["e5_config_sha256"],
        "weights": settings["e5_weights"],
        "embedding": settings["embedding"],
        "versions": settings["versions"],
    }
    cache_id = hashlib.sha256(json.dumps(cache_config, sort_keys=True).encode()).hexdigest()[:20]
    folder = ROOT / "stores/nlp12" / domain / cache_id
    matrix_file = folder / "embeddings.npy"
    manifest_file = folder / "manifest.json"
    if matrix_file.exists() or manifest_file.exists():
        if not (matrix_file.is_file() and manifest_file.is_file()):
            raise RuntimeError(f"Incomplete existing E5 cache at {folder}")
        cached = json.loads(manifest_file.read_text(encoding="utf-8"))
        if cached["config"] != cache_config or cached["sha256"] != sha256(matrix_file):
            raise RuntimeError(f"E5 cache verification failed at {folder}")
        matrix = np.load(matrix_file, allow_pickle=False)
        print(f"Reusing verified E5 cache {cache_id}", flush=True)
    else:
        folder.mkdir(parents=True, exist_ok=True)
        matrix = e5.encode(texts, "passage")
        temporary = folder / "embeddings.tmp.npy"
        np.save(temporary, matrix)
        temporary.replace(matrix_file)
        write_json(manifest_file, {"config": cache_config, "sha256": sha256(matrix_file)})
    if matrix.shape != (len(texts), EMBEDDING["dimension"]) or not np.isfinite(matrix).all():
        raise RuntimeError("E5 matrix does not match the official message order")
    return e5, matrix, cache_id


class MeasuredQwen(LocalQwen):
    """The v1 chat call with measurements of the actual generated IDs."""

    def __init__(self, path):
        super().__init__(path, GENERATION["max_input_tokens"])
        self.tokenizer.padding_side = "left"
        self.completed_prompts = {}

    def chat_many(self, system_prompt, user_prompts, max_tokens):
        keys = [(system_prompt, prompt, max_tokens) for prompt in user_prompts]
        pending = {key: None for key in keys if key not in self.completed_prompts}
        if pending:
            new_outputs = self.generate_batch(system_prompt, [key[1] for key in pending], max_tokens)
            self.completed_prompts.update(zip(pending, new_outputs, strict=True))
        outputs = []
        for key in keys:
            answer, measurement = self.completed_prompts[key]
            reused = key not in pending
            outputs.append((answer, dict(measurement, reused=reused, seconds=0.0 if reused else measurement["seconds"])))
            pending.pop(key, None)
        return outputs

    def generate_batch(self, system_prompt, user_prompts, max_tokens):
        started = perf_counter()
        texts = [self.tokenizer.apply_chat_template(
            [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
            tokenize=False, add_generation_prompt=True, enable_thinking=False,
        ) for user_prompt in user_prompts]
        inputs = self.tokenizer(
            texts, return_tensors="pt", padding=True, pad_to_multiple_of=None,
        )
        width = inputs["input_ids"].shape[1]
        lengths = inputs["attention_mask"].sum(dim=1).tolist()
        if width > self.max_input_tokens or width + max_tokens > self.model.config.max_position_embeddings:
            raise ValueError(f"Prompt length {width} exceeds the configured input or context limit")
        inputs = inputs.to("cuda")
        with torch.inference_mode():
            output = self.model.generate(
                **inputs, max_new_tokens=max_tokens, do_sample=False,
                pad_token_id=self.tokenizer.eos_token_id, use_cache=True,
            )
        stop_ids = self.model.generation_config.eos_token_id
        stop_ids = set(stop_ids if isinstance(stop_ids, list) else [stop_ids])
        outputs = []
        for ids, length in zip(output[:, width:].cpu().tolist(), lengths):
            stop = next((position + 1 for position, token in enumerate(ids) if token in stop_ids), None)
            generated = ids[:stop]
            answer = self.tokenizer.decode(generated, skip_special_tokens=True).strip()
            if not answer:
                raise RuntimeError("Qwen returned an empty response")
            outputs.append((answer, {
                "input_tokens": length,
                "generated_tokens": len(generated),
                "finish_reason": "eos" if stop is not None else "length",
                "batch_size": len(user_prompts),
            }))
        seconds = perf_counter() - started
        for _, measurement in outputs:
            measurement["seconds"] = seconds / len(user_prompts)
        return outputs
