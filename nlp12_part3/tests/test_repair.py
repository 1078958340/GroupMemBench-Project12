import unittest

import numpy as np

from nlp12_part3.hybrid import HybridRetriever
from nlp12_part3.repair import EvidenceRepairs, relative_date_annotation
from nlp12_part3.retrieval import ReplyGraph, RetrievalConfig


class Lexical:
    idf = {}

    def get_scores(self, tokens):
        return np.arange(13, 0, -1)


class Part2RepairTest(unittest.TestCase):
    def setUp(self):
        texts = ["load and validation remain under review"] * 10 + [
            "revise the current alert limit to two warnings",
            "the validation deadline is tomorrow",
            "we keep load validation blocked until retry counters match",
        ]
        messages = [
            {"msg_node": f"Msg_{i}", "_channel": "Example", "author": "User_1",
             "phase_name": "Policy Design", "timestamp": f"2025-01-{i+1:02d}", "content": text}
            for i, text in enumerate(texts)
        ]
        messages[10]["reply_to"] = "Msg_0"
        self.matrix = np.eye(13)
        tokenize = lambda value: value.replace("?", "").lower().split()
        self.hybrid = HybridRetriever(
            ReplyGraph(messages), self.matrix, Lexical(), tokenize, RetrievalConfig(), texts,
        )
        self.repair = EvidenceRepairs(self.hybrid)

    def test_updates_replace_proven_older_evidence_in_place(self):
        q = "What is the current alert limit?"
        prepared = self.hybrid.prepare(q, self.matrix[10], q, None)
        selected, trace = self.repair.rank(prepared, "repair_update", 10)
        self.assertEqual(selected, [10, *range(1, 10)])
        self.assertEqual(trace["repair"]["reply_chain"], ["Msg_0", "Msg_10"])
        combined, trace = self.repair.rank(prepared, "repair_update_resolved_date", 10)
        self.assertEqual(selected, combined)
        self.assertEqual(trace["presentation"], "relative_date_annotation")

    def test_date_and_coverage_preserve_top_six(self):
        for method, q, row in (
            ("repair_date", "What is the validation deadline in Policy Design?", 11),
            ("repair_coverage", "What is blocking load validation?", 12),
        ):
            prepared = self.hybrid.prepare(q, self.matrix[row], q, None)
            selected, trace = self.repair.rank(prepared, method, 10)
            self.assertEqual(selected, [*range(9), row])
            self.assertEqual([r["message_id"] for r in trace["selected"]], [f"Msg_{i}" for i in selected])

    def test_relative_date_annotation_uses_only_the_message_timestamp(self):
        message = {"timestamp": "2025-07-13T23:28:00", "content": "Freeze it today and audit tomorrow."}
        annotation = relative_date_annotation(message, "When is the freeze?")
        self.assertIn("today = 2025-07-13", annotation)
        self.assertIn("tomorrow = 2025-07-14", annotation)
        self.assertEqual(relative_date_annotation(message, "Who is the approver?"), "")
        self.assertEqual(relative_date_annotation(dict(message, timestamp="unknown"), "When?"), "")


if __name__ == "__main__":
    unittest.main()
