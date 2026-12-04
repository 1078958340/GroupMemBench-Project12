import re
import unittest

import numpy as np

from nlp12_part3.evidence import event_query, requested_cues, substitutions
from nlp12_part3.hybrid import HYBRID_METHODS, HybridRetriever
from nlp12_part3.retrieval import ReplyGraph, RetrievalConfig
from nlp12_part3.scope_ablation import adds_fact, fact_values, relation_bonus, scope_only_ranks


class Lexical:
    idf = {"validation": 2.0, "blocked": 2.0}

    def get_scores(self, tokens):
        return np.arange(14, 0, -1)


class TopicalLexical(Lexical):
    def get_scores(self, tokens):
        if tokens == ["validation"]:
            scores = np.zeros(14)
            scores[[0, 10, 11]] = [1, 3, 2]
            return scores
        return super().get_scores(tokens)


class HybridTest(unittest.TestCase):
    def test_scope_first_ranks_the_scoped_rows_before_applying_the_topic_limit(self):
        scores = np.array([20, 10, 9, 3, 3])
        scoped = np.array([False, False, False, True, True])
        self.assertEqual(scope_only_ranks(scores, scoped).tolist(), [6, 6, 6, 1, 2])

    def test_relation_bonus_rewards_asserted_ownership_over_an_open_question(self):
        texts = ["@Platform owns the branch rebase cases.", "Who owns the branch rebase cases?"]
        messages = [{"msg_node": f"Msg_{i}", "_channel": "Example"} for i in range(len(texts))]
        tokenize = lambda text: re.findall(r"[a-z0-9_]+", text.lower())
        hybrid = HybridRetriever(ReplyGraph(messages), np.eye(2), Lexical(), tokenize, RetrievalConfig(), texts)
        scores, wanted = relation_bonus(hybrid, "Who owns the branch rebase cases?", [0, 1])
        self.assertEqual(wanted, ["owner"])
        self.assertGreater(scores[0], 0)
        self.assertEqual(scores[1], 0)

    def test_fact_dedup_keeps_date_owner_and_condition_differences(self):
        def extract(text):
            return fact_values(text, "2025-07-17T09:00:00", lambda x: re.findall(r"[a-z0-9_]+", x.lower()))

        prior = extract("@Platform owns the release. Lock by Friday, only if replay preserves ordering.")
        duplicate = extract("@Platform owns the release. Lock by 2025-07-18, only if replay preserves ordering.")
        self.assertFalse(adds_fact(duplicate, prior))
        for text in (
            "@Platform owns the release. Lock by July 25, only if replay preserves ordering.",
            "@QA owns the release. Lock by Friday, only if replay preserves ordering.",
            "@Platform owns the release. Lock by Friday, unless replay preserves ordering.",
        ):
            self.assertTrue(adds_fact(extract(text), prior))

    def test_event_query_discards_format_and_intro_but_keeps_action_and_owner(self):
        question = "Based on last week's QA rerun, what is the date (YYYY-MM-DD) for Finance and IT to lock enqueue thresholds?"
        tokens, body = event_query(question, lambda text: re.findall(r"[a-z0-9_]+", text.lower()))
        self.assertEqual(tokens, ["finance", "it", "lock", "enqueue", "thresholds"])
        self.assertEqual(requested_cues(body), ["date"])

    def test_complement_compares_each_candidate_against_the_same_nine_messages(self):
        relevance = np.array([1.0] * 5 + [0.65] * 5 + [0.80, 0.75, 0.70, 0.61])
        topic = np.zeros((14, 0))
        cues = np.zeros((14, 1))
        cues[13] = 1.0
        duplicate = np.zeros((14, 14))
        duplicate[10, 0] = 1.0
        original = list(range(10))
        plain, _ = substitutions(original, relevance, None, 0.18)
        covered, swaps = substitutions(original, relevance, (topic, cues, duplicate), 0.18)
        self.assertEqual(plain[:5], original[:5])
        self.assertEqual(covered[:5], original[:5])
        self.assertEqual(set(plain) - set(original), {10, 11, 12})
        self.assertEqual(set(covered) - set(original), {11, 12, 13})
        self.assertEqual(len(swaps), 3)

    def test_scope_adds_at_most_two_and_respects_lexical_anchors(self):
        phase = "Policy Design"
        messages = [
            {"msg_node": f"Msg_{i}", "_channel": "Example", "author": "User_1",
             "phase_name": phase if i >= 10 else "Review Stage"}
            for i in range(14)
        ]
        matrix = np.eye(14)
        texts = [""] * 14
        texts[13] = "We will keep validation blocked until the checks are explicit."
        hybrid = HybridRetriever(ReplyGraph(messages), matrix, Lexical(), str.split, RetrievalConfig(), texts)
        parsed = hybrid.prepare("question", matrix[10], "Who decided this in Policy Design?", None)
        scope, _ = hybrid.rank(parsed, "hybrid_scope", 10)
        self.assertEqual(scope[:6], list(range(6)))
        self.assertEqual(sum(i >= 10 for i in scope), 2)
        for method in ("hybrid_scope_query", "hybrid_scope_intent", "hybrid_scope_reply"):
            rows, _ = hybrid.rank(parsed, method, 10)
            self.assertEqual(rows[:6], list(range(6)))
            self.assertEqual(sum(i >= 10 for i in rows), 2)
        budget, _ = hybrid.rank(parsed, "hybrid_scope_budget", 10)
        self.assertEqual(budget[:5], list(range(5)))
        self.assertEqual(sum(i >= 10 for i in budget), 3)
        blocked = hybrid.prepare("blocked", matrix[10], "How long is validation blocked during Policy Design?", None)
        selected, trace = hybrid.rank(blocked, "hybrid_scope_intent", 10)
        self.assertIn(13, selected)
        self.assertIn("dependency", trace["scope"]["matched_intents"])
        for method in HYBRID_METHODS:
            selected, trace = hybrid.rank(parsed, method, 10)
            self.assertEqual(len(set(selected)), 10)
            self.assertEqual([f"Msg_{i}" for i in selected], [row["message_id"] for row in trace["selected"]])

    def test_coverage_requires_topical_matches_even_when_the_phase_is_covered(self):
        messages = [
            {"msg_node": f"Msg_{i}", "_channel": "Example", "author": "User_1",
             "phase_name": "Policy Design" if i in {0, 1, 2, 10, 11} else "Review Stage"}
            for i in range(14)
        ]
        matrix = np.eye(14)
        hybrid = HybridRetriever(ReplyGraph(messages), matrix, TopicalLexical(), str.split, RetrievalConfig(), [""] * 14)
        prepared = hybrid.prepare("question", matrix[10], "Policy Design validation", None)
        original, _ = hybrid.rank(prepared, "hybrid_scope_query", 10)
        selected, trace = hybrid.rank(prepared, "hybrid_scope_topic", 10)
        self.assertEqual(original, list(range(10)))
        self.assertEqual(selected, list(range(8)) + [10, 11])
        self.assertEqual(trace["scope"]["metadata_coverage"], 3)
        self.assertEqual(trace["scope"]["topic_coverage"], 1)

    def test_guarded_topic_filter_retains_scope_recall_when_topical_candidates_are_sparse(self):
        messages = [
            {"msg_node": f"Msg_{i}", "_channel": "Example", "author": "User_1",
             "phase_name": "Policy Design" if i >= 11 else "Review Stage"}
            for i in range(14)
        ]
        matrix = np.eye(14)
        hybrid = HybridRetriever(ReplyGraph(messages), matrix, TopicalLexical(), str.split, RetrievalConfig(), [""] * 14)
        prepared = hybrid.prepare("question", matrix[11], "Policy Design validation", None)
        budget, _ = hybrid.rank(prepared, "hybrid_scope_budget", 10)
        topic, _ = hybrid.rank(prepared, "hybrid_scope_topic", 10)
        guarded, trace = hybrid.rank(prepared, "hybrid_scope_budget_topic", 10)
        self.assertIn(12, guarded)
        self.assertNotIn(12, topic)
        self.assertEqual(guarded, budget)
        self.assertFalse(trace["scope"]["used_topic_coverage"])

    def test_unscoped_consensus_needs_both_rankings_and_replaces_one_tail_message(self):
        messages = [
            {"msg_node": f"Msg_{i}", "_channel": "Example", "author": "User_1", "phase_name": "Policy Design"}
            for i in range(14)
        ]
        matrix = np.eye(14)
        hybrid = HybridRetriever(ReplyGraph(messages), matrix, Lexical(), str.split, RetrievalConfig(), [""] * 14)
        prepared = hybrid.prepare("validation", matrix[10], "Is validation complete?", None)
        original, _ = hybrid.rank(prepared, "hybrid_scope_query", 10)
        selected, trace = hybrid.rank(prepared, "hybrid_scope_consensus", 10)
        self.assertEqual(original, list(range(10)))
        self.assertEqual(selected, list(range(9)) + [10])
        self.assertEqual(trace["scope"]["consensus_candidates"], 1)

        scoped = hybrid.prepare("validation", matrix[10], "Is validation complete in Policy Design?", None)
        selected, _ = hybrid.rank(scoped, "hybrid_scope_consensus", 10)
        self.assertEqual(selected, original)


if __name__ == "__main__":
    unittest.main()
