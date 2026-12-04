import unittest

import numpy as np

from nlp12_part3.retrieval import ReplyGraph, RetrievalConfig, StructuredRetriever


def message(msg_id, parent=None, author="User_1", group="ReviewAgent"):
    return {"msg_node": msg_id, "reply_to": parent, "author": author, "_channel": group}


class RetrievalTest(unittest.TestCase):
    def test_bounded_edges_and_shortest_paths(self):
        graph = ReplyGraph([
            message("root"), message("child", "root"), message("later", "child"),
            message("other_child", "root"), message("different_group", "root", group="Other"),
            message("orphan", "nonexistent"),
        ])
        scores = np.array([1.0, 0.9, 0.8, 0.7, 0.6, 0.5])
        one = graph.expand([0], scores, RetrievalConfig(max_hops=1, max_children=1))
        two = graph.expand([0], scores, RetrievalConfig(max_hops=2, max_children=1))
        self.assertEqual(one, {1: (0, [(1, "child")])})
        self.assertEqual(two, {1: (0, [(1, "child")]), 2: (0, [(1, "child"), (2, "child")])})
        self.assertEqual(graph.expand([1], scores, RetrievalConfig(max_hops=1))[0], (1, [(0, "parent")]))
        self.assertEqual(graph.stats, {"reply_edges": 3, "unresolved_replies": 2})

    def test_pool_is_shared_and_selection_is_stable(self):
        messages = [message("a", "c"), message("b"), message("c"), message("d")]
        matrix = np.array([[1, 0], [1, 0], [0.8, 0.6], [0.8, -0.6]])
        config = RetrievalConfig(pool_size=4, seed_count=1, reply_weight=0.8, redundancy_weight=0.5)
        retriever = StructuredRetriever(messages, matrix, config)
        embedding = np.array([1, 0])
        static_rows, static = retriever.rank(embedding, "What is the priority?", "", "reply_rerank", 3)
        dynamic_rows, dynamic = retriever.rank(embedding, "What is the priority?", "", "reply_set", 3)
        self.assertEqual(static["candidates"], dynamic["candidates"])
        self.assertEqual(static_rows, [0, 1, 2])
        self.assertEqual(dynamic_rows, [0, 2, 1])
        self.assertEqual(len(set(dynamic_rows)), 3)
        self.assertEqual(dynamic, retriever.rank(embedding, "What is the priority?", "", "reply_set", 3)[1])

    def test_speaker_and_explicit_group_change_order(self):
        messages = [
            message("sem", author="User_2", group="StatusAgent"),
            message("both", author="User_1"),
            message("speaker", author="User_1", group="StatusAgent"),
        ]
        matrix = np.array([[1.0, 0.0], [1.0, 0.0], [1.0, 0.0]])
        retriever = StructuredRetriever(messages, matrix, RetrievalConfig(pool_size=3, seed_count=1))
        rows, trace = retriever.rank(np.array([1, 0]), "What did I say in ReviewAgent?", "User_1", "dense_rerank", 3)
        self.assertEqual(rows, [1, 2, 0])
        self.assertGreater(trace["candidates"][1]["speaker_bonus"], 0)
        self.assertGreater(trace["candidates"][1]["group_bonus"], 0)

    def test_revision_bonus_requires_later_descendant_by_same_author(self):
        messages = [
            dict(message("old"), timestamp="2025-06-01T01:00:00"),
            dict(message("question", "old", author="User_2"), timestamp="2025-06-01T02:00:00"),
            dict(message("revision", "question"), timestamp="2025-06-01T03:00:00", content="Revise the rule."),
            dict(message("other_author", "old", author="User_2"), timestamp="2025-06-01T04:00:00", content="Revise it."),
        ]
        graph = ReplyGraph(messages)
        self.assertFalse(graph.is_later_revision(0, 2, 1))
        self.assertTrue(graph.is_later_revision(0, 2, 2))
        self.assertFalse(graph.is_later_revision(0, 3, 2))
        self.assertFalse(graph.is_later_revision(2, 0, 2))


if __name__ == "__main__":
    unittest.main()
