"""CPU-only integration checks; models are stubbed, official QA code is real."""

import contextlib
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from nlp12_local import prepare_splits as splitting
from nlp12_local import run_baselines as runner


class SplitTests(unittest.TestCase):
    def test_partition_and_seed(self):
        for n in (3, 15, 28, 29, 32, 36, 37, 41, 43, 45, 48):
            rows = [{"id": f"q{i}", "question": f"Question {i}", "answer": "GOLD_ONLY"} for i in range(n)]
            buckets = splitting.assign_rows(rows, 42, "Finance", "multi_hop")
            flattened = [row["id"] for subset in buckets.values() for row in subset]
            self.assertEqual(len(flattened), n)
            self.assertEqual(set(flattened), {row["id"] for row in rows})
            self.assertEqual(buckets, splitting.assign_rows(rows, 42, "Finance", "multi_hop"))
            self.assertNotEqual(buckets, splitting.assign_rows(rows, 43, "Finance", "multi_hop"))
            self.assertTrue(all(buckets.values()))

    def test_duplicate_ids_rejected(self):
        with self.assertRaises(ValueError):
            splitting.assign_rows([{"id": "same"}] * 5, 42, "Finance", "multi_hop")


class RunnerIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.upstream = Path(os.environ.get("NLP12_TEST_UPSTREAM", str(splitting.ROOT)))

    def setUp(self):
        self.old_cwd = Path.cwd()
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        for relative in json.loads((Path(runner.__file__).parent / "upstream_reference.json").read_text()):
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.upstream / relative, target)
        for domain in splitting.DOMAINS:
            for qtype in splitting.QTYPES:
                path = self.root / "questions" / domain / f"{qtype}.jsonl"
                path.parent.mkdir(parents=True, exist_ok=True)
                rows = [{"id": f"{qtype}_{i}", "question": f"When is meeting {i}?", "answer": "GOLD_ONLY", "asking_user_id": "User_1"} for i in range(10)]
                path.write_text("".join(json.dumps(row) + "\n" for row in rows))
            conv = self.root / "data/final" / domain / f"synthetic_domain_channels_rolevariants_{domain}.json"
            conv.parent.mkdir(parents=True, exist_ok=True)
            conv.write_text(json.dumps({"General": [
                {"msg_node": f"Msg_{i}", "author": "User_1", "content": f"Meeting {i} happens on Thursday", "timestamp": f"2026-01-{i + 1:02d}"} for i in range(5)
            ]}))
        for folder in ("Qwen3-8B", "e5-base-v2"):
            target = self.root / "models" / folder
            target.mkdir(parents=True)
            (target / "config.json").write_text("{}")
            (target / "model.safetensors").write_bytes(b"stub")
        (self.root / "models/Qwen3-8B/model.safetensors.index.json").write_text(json.dumps({"weight_map": {"weight": "model.safetensors"}}))
        with contextlib.redirect_stdout(io.StringIO()):
            splitting.prepare(self.root)

    def tearDown(self):
        os.chdir(self.old_cwd)
        for name in list(sys.modules):
            if name == "llm_utils" or name == "baselines" or name.startswith("baselines."):
                del sys.modules[name]
        self.temp.cleanup()

    def run_stubbed(self, *, per_type=1):
        calls = []
        class Qwen:
            def __init__(self, *args):
                pass
            def chat(self, system, user, max_tokens):
                if "strict judge" in system:
                    self_outer.assertIn("GOLD_ONLY", user)
                    calls.append("judge")
                    return "Final: Correct"
                self_outer.assertNotIn("GOLD_ONLY", user)
                calls.append("answer")
                return "Final: Thursday"
        class E5:
            def __init__(self, *args):
                pass
            def encode(self, texts, kind):
                self_outer.assertTrue(all("GOLD_ONLY" not in text for text in texts))
                out = np.zeros((len(texts), 768), dtype=np.float32)
                for i, text in enumerate(texts):
                    out[i, hashlib.sha256(text.encode()).digest()[0]] = 1
                return out
        class BM25:
            def __init__(self, tokens):
                self.tokens = tokens
            def get_scores(self, query):
                self_outer.assertNotIn("gold_only", query)
                return np.asarray([len(set(query) & set(tokens)) for tokens in self.tokens])
        class Progress:
            def __init__(self, iterable, **kwargs):
                self.iterable = iterable
            def __iter__(self):
                return iter(self.iterable)
            def set_postfix_str(self, text):
                pass
        self_outer = self
        torch = types.ModuleType("torch")
        torch.manual_seed = lambda seed: None
        torch.version = types.SimpleNamespace(cuda="test")
        torch.cuda = types.SimpleNamespace(is_available=lambda: True, get_device_name=lambda i: "test_gpu")
        ranks = types.ModuleType("rank_bm25")
        ranks.BM25Okapi = BM25
        openai = types.ModuleType("openai")
        openai.OpenAI = object
        openai.AzureOpenAI = object
        tqdm = types.ModuleType("tqdm")
        auto = types.ModuleType("tqdm.auto")
        auto.tqdm = Progress
        local_models = types.ModuleType("nlp12_local.local_models")
        local_models.LocalQwen = Qwen
        local_models.E5Embedder = E5
        argv = ["run_baselines", "--domain", "Finance", "--method", "both", "--per-type", str(per_type), "--top-k", "2", "--qwen-path", str(self.root / "models/Qwen3-8B"), "--e5-path", str(self.root / "models/e5-base-v2")]
        stubs = {"torch": torch, "rank_bm25": ranks, "openai": openai, "tqdm": tqdm, "tqdm.auto": auto, "nlp12_local.local_models": local_models}
        with patch.dict(sys.modules, stubs), patch.object(runner, "ROOT", self.root), patch.object(sys, "argv", argv), patch("importlib.metadata.version", return_value="test"), patch("subprocess.check_output", return_value="stub\n"), contextlib.redirect_stdout(io.StringIO()):
            sys.path.insert(0, str(self.root))
            try:
                runner.main()
            finally:
                sys.path.remove(str(self.root))
        return calls

    def test_official_qa_wiring_and_resume(self):
        calls = self.run_stubbed()
        self.assertEqual(calls.count("answer"), 12)
        self.assertEqual(calls.count("judge"), 12)
        out = self.root / "results/nlp12/smoke_finance_v1/Finance"
        summary = json.loads((out / "summary.json").read_text())
        self.assertEqual(summary["overall"]["bm25"]["total"], 6)
        self.assertEqual(summary["overall"]["dense"]["total"], 6)
        row = splitting.read_jsonl(out / "dense__multi_hop.jsonl")[0]
        self.assertEqual(row["reference_answer"], "GOLD_ONLY")
        self.assertEqual(len(row["retrieved_message_ids"]), 2)
        self.assertEqual(row["split"], "dev")
        self.assertEqual(self.run_stubbed(), [])
        with self.assertRaisesRegex(RuntimeError, "different configuration"):
            self.run_stubbed(per_type=2)

    def test_changed_split_rejected(self):
        path = self.root / "splits/nlp12_v1/dev/Finance/multi_hop.jsonl"
        path.write_text(path.read_text() + "\n")
        with self.assertRaisesRegex(RuntimeError, "Frozen split"):
            self.run_stubbed()

    def test_changed_upstream_rejected(self):
        path = self.root / "baselines/rag_common/eval_lib.py"
        path.write_text(path.read_text() + "# changed\n")
        with patch.object(runner, "ROOT", self.root), self.assertRaisesRegex(RuntimeError, "differs"):
            runner.verify_upstream()


if __name__ == "__main__":
    unittest.main()
