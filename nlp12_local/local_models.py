"""Model adapters. Retrieval receives query text and conversation text only."""

import numpy as np
import torch
import torch.nn.functional as F
from tqdm.auto import tqdm
from transformers import AutoModel, AutoModelForCausalLM, AutoTokenizer


class LocalQwen:
    def __init__(self, model_path, max_input_tokens=16384):
        self.max_input_tokens = max_input_tokens
        self.tokenizer = AutoTokenizer.from_pretrained(str(model_path), local_files_only=True)
        self.model = AutoModelForCausalLM.from_pretrained(
            str(model_path), local_files_only=True, dtype=torch.bfloat16,
            device_map={"": 0}, attn_implementation="sdpa",
        ).eval()

    def chat(self, system_prompt, user_prompt, max_tokens):
        text = self.tokenizer.apply_chat_template(
            [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
            tokenize=False, add_generation_prompt=True, enable_thinking=False,
        )
        inputs = self.tokenizer(text, return_tensors="pt").to("cuda")
        length = inputs["input_ids"].shape[1]
        if length > self.max_input_tokens:
            raise ValueError(f"Prompt has {length} tokens; limit is {self.max_input_tokens}. No silent truncation performed.")
        if length + max_tokens > self.model.config.max_position_embeddings:
            raise ValueError("Input plus generation would exceed model context length.")
        with torch.inference_mode():
            output = self.model.generate(
                **inputs, max_new_tokens=max_tokens, do_sample=False,
                pad_token_id=self.tokenizer.eos_token_id, use_cache=True,
            )
        answer = self.tokenizer.decode(output[0, length:], skip_special_tokens=True).strip()
        if not answer:
            raise RuntimeError("Qwen returned an empty response.")
        return answer


class E5Embedder:
    def __init__(self, model_path, batch_size=16):
        self.batch_size = batch_size
        self.tokenizer = AutoTokenizer.from_pretrained(str(model_path), local_files_only=True)
        self.model = AutoModel.from_pretrained(str(model_path), local_files_only=True).to("cuda").eval()

    def encode(self, texts, kind):
        if kind not in ("query", "passage"):
            raise ValueError(kind)
        if not texts:
            return np.empty((0, 768), dtype=np.float32)
        batches = []
        starts = range(0, len(texts), self.batch_size)
        if len(texts) > self.batch_size:
            starts = tqdm(starts, desc=f"E5 {kind}", unit="batch")
        for start in starts:
            chunk = [f"{kind}: {text or ' '}" for text in texts[start:start + self.batch_size]]
            tokens = self.tokenizer(chunk, padding=True, truncation=True, max_length=512, return_tensors="pt").to("cuda")
            with torch.inference_mode():
                hidden = self.model(**tokens).last_hidden_state
                mask = tokens["attention_mask"].unsqueeze(-1)
                pooled = (hidden * mask).sum(1) / mask.sum(1)
                normalized = F.normalize(pooled, p=2, dim=1)
            batches.append(normalized.cpu().float().numpy())
        return np.concatenate(batches, axis=0)
