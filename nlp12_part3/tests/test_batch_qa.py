import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from baselines.rag_common import eval_lib

from nlp12_part3.batch_qa import run_batch_qa


class BatchPromptTest(unittest.TestCase):
    def test_prompt_and_result_parity(self):
        questions = [
            {"id": "q1", "question": "Who did I ask?", "answer": "GOLD_ONE", "asking_user_id": "User_6"},
            {"id": "q2", "question": "When?", "answer": "GOLD_TWO"},
        ]
        messages = [
            {"msg_node": "Msg_1", "_channel": "Example", "author": "User_6", "content": "On Friday."}
        ]
        historical_calls = []
        observed_calls = []
        original_queries = []
        batch_queries = []

        def answer(max_tokens):
            return "Rationale\nFinal: Correct" if max_tokens == 256 else "Evidence\nFinal: Friday"

        def call_chat(client, model, system, user, max_tokens):
            historical_calls.append((system, user, max_tokens))
            return answer(max_tokens)

        class QA:
            def chat_many(self, system, users, max_tokens):
                observed_calls.extend((system, user, max_tokens) for user in users)
                return [(answer(max_tokens), {}) for _ in users]

        def original_retrieve(query, k):
            original_queries.append((query, k))
            return [0]

        def batch_retrieve(query, k):
            batch_queries.append((query, k))
            return [0]

        with tempfile.TemporaryDirectory() as folder, patch.object(eval_lib, "call_chat", call_chat):
            file = Path(folder) / "result.jsonl"
            eval_lib.run_qa(
                questions=questions, messages=messages, retrieve=original_retrieve, top_k=10,
                client=None, agent_model="test", judge_model="test", agent_system="agent",
                judge_system="judge", output_jsonl=str(file),
            )
            expected = [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]
        result = list(run_batch_qa(questions, messages, batch_retrieve, 10, QA(), "agent", "judge", 8))
        for stage in (512, 256):
            self.assertEqual(
                [call for call in historical_calls if call[-1] == stage],
                [call for call in observed_calls if call[-1] == stage],
            )
        self.assertEqual(original_queries, batch_queries)
        self.assertEqual(expected, [{k: v for k, v in row.items() if k != "model_calls"} for row in result])


if __name__ == "__main__":
    unittest.main()
