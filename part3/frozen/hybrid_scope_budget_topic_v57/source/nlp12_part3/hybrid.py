"""Candidate upgrades that preserve lexical anchors or target missing context."""

import re
from dataclasses import dataclass, replace

import numpy as np

from .retrieval import FIRST_PERSON, USER_ID, normalized_phrase


@dataclass(frozen=True)
class ScopePolicy:
    protected: int = 6
    replacements: int = 2
    focal_weight: float = 0.0
    topical_coverage: bool = False
    preserve_scope_coverage: bool = False
    unscoped_consensus: bool = False


QUERY_POLICY = ScopePolicy(focal_weight=0.35)
SCOPE_POLICIES = {
    "hybrid_scope": ScopePolicy(),
    "hybrid_scope_query": QUERY_POLICY,
    "hybrid_scope_intent": ScopePolicy(),
    "hybrid_scope_reply": ScopePolicy(),
    "hybrid_scope_topic": replace(QUERY_POLICY, topical_coverage=True),
    "hybrid_scope_budget": replace(QUERY_POLICY, protected=5, replacements=3),
    "hybrid_scope_consensus": replace(QUERY_POLICY, unscoped_consensus=True),
    "hybrid_scope_budget_topic": replace(
        QUERY_POLICY, protected=5, replacements=3, topical_coverage=True, preserve_scope_coverage=True,
    ),
}
SCOPE_METHODS = tuple(SCOPE_POLICIES)
ANCHOR_COUNTS = {"hybrid_fusion": 0, "hybrid_anchor": 6, "hybrid_reply": 4}
HYBRID_METHODS = (*ANCHOR_COUNTS, *SCOPE_METHODS)
TOPIC_RANK_LIMIT = 64
CONSENSUS_BM25_LIMIT = 20
CONSENSUS_DENSE_LIMIT = 10

INTENT_PATTERNS = (
    ("dependency", r"\b(?:block(?:ed|ing)?|prerequisite|depend(?:ency|s)|hold(?:ing)?)\b",
     r"\b(?:block(?:ed|ing)?|hold(?:ing)?|keep|wait)\b[^.!?]{0,100}\b(?:until|unless|pending)\b"),
    ("decision", r"\b(?:decid(?:e|ed|ing)|decision|cho(?:ice|ose|sen)|finaliz(?:e|ed|ing)|agreed)\b",
     r"\b(?:decid(?:e|ed)|agreed|settled|approved|confirmed|finalized|we(?:'ll| will)|whether)\b"),
    ("uncertainty", r"\b(?:ambigu(?:ity|ous)|unresolved|unclear|uncertainty)\b",
     r"\b(?:ambiguous|ambiguity|unclear|unresolved|whether|still open|undecided)\b"),
    ("deadline", r"\b(?:when|which date|what date|deadlines?|how long)\b",
     r"\b(?:today|tomorrow|by (?:eod|cob|end of|monday|tuesday|wednesday|thursday|friday)|20\d{2}-\d\d-\d\d)\b"),
)


class HybridRetriever:
    def __init__(self, graph, matrix, bm25, tokenize, config, texts):
        self.graph = graph
        self.matrix = matrix
        self.bm25 = bm25
        self.tokenize = tokenize
        self.config = config
        self.texts = texts
        self.phase_names = sorted(
            {p for p in graph.phases if len(p.split()) >= 2}, key=lambda name: (-len(name), name)
        )
        self.speakers = np.array(graph.speakers)
        self.groups = np.array(graph.groups)
        self.phases = np.array(graph.phases)

    def prepare(self, query, vector, question, asker):
        lexical = self.bm25.get_scores(self.tokenize(query))
        dense = self.matrix @ vector
        lexical_order = np.argsort(-lexical, kind="stable")
        dense_order = np.argsort(-dense, kind="stable")
        lexical_rank = np.empty(len(lexical), dtype=np.int32)
        dense_rank = np.empty(len(dense), dtype=np.int32)
        lexical_rank[lexical_order] = np.arange(1, len(lexical) + 1)
        dense_rank[dense_order] = np.arange(1, len(dense) + 1)
        fusion = 1.0 / (12 + lexical_rank) + 0.65 / (12 + dense_rank)
        fusion /= (1.0 + 0.65) / 13

        phrase = f" {normalized_phrase(question)} "
        phase = next((name for name in self.phase_names if f" {name} " in phrase), "")
        groups = [group for group, name in self.graph.group_names.items() if name and f" {name} " in phrase]
        people = {f"user_{match}" for match in USER_ID.findall(question)}
        if asker and FIRST_PERSON.search(question):
            people.add(asker.casefold())
        phase_match = self.phases == phase if phase else np.zeros(len(lexical), dtype=bool)
        group_match = np.isin(self.groups, groups)
        speaker_match = np.isin(self.speakers, sorted(people))
        scope = phase_match * 0.23 + group_match * 0.24 + speaker_match * 0.17
        focal = phrase
        for match in (phase, *(self.graph.group_names[group] for group in sorted(groups))):
            if match:
                focal = focal.replace(f" {match} ", " ")
        consensus_order = lexical_order[:CONSENSUS_BM25_LIMIT]
        return {
            "lexical": lexical_order[:32].tolist(), "dense": dense_order[:32].tolist(), "cosine": dense,
            "lexical_rank": lexical_rank, "dense_rank": dense_rank, "fusion": fusion,
            "positive_lexical": consensus_order[lexical[consensus_order] > 0],
            "scope": scope, "intent": {"phase": phase, "groups": sorted(groups), "speakers": sorted(people)},
            "scope_max": float(scope.max()), "question": question,
            "focal_tokens": self.tokenize(focal) if focal != phrase else [],
        }

    def topical_bm25(self, prepared):
        if "topical_bm25" not in prepared:
            tokens = prepared["focal_tokens"] or self.tokenize(USER_ID.sub(" ", prepared["question"]))
            scores = self.bm25.get_scores(tokens)
            order = np.argsort(-scores, kind="stable")
            ranks = np.empty(len(order), dtype=np.int32)
            ranks[order] = np.arange(1, len(order) + 1)
            prepared["topical_bm25"] = (scores, ranks)
        return prepared["topical_bm25"]

    def consensus_addition(self, prepared, base, original, protected):
        tail = original[protected:]
        eligible = [
            row for row in prepared["positive_lexical"]
            if row not in original and prepared["dense_rank"][row] <= CONSENSUS_DENSE_LIMIT
        ]
        metadata = {"consensus_candidates": len(eligible)}
        if not tail or not eligible:
            return [], set(), {}, metadata
        best = max(eligible, key=lambda row: (base[row], -row))
        weakest = min(tail, key=lambda row: (base[row], -row))
        if base[best] <= base[weakest]:
            return [], set(), {}, metadata
        return [int(best)], {weakest}, {}, metadata

    def scope_additions(self, prepared, base, original, method):
        policy = SCOPE_POLICIES[method]
        scope = prepared["scope"]
        strongest = prepared["scope_max"]
        if strongest <= 0:
            if policy.unscoped_consensus and not any(prepared["intent"].values()):
                return self.consensus_addition(prepared, base, original, policy.protected)
            return [], set(), {}, {}

        within_scope = scope >= strongest
        covered = within_scope
        outside = np.ones(len(scope), dtype=bool)
        outside[original] = False
        metadata = {}
        if policy.topical_coverage:
            topical_scores, topical_ranks = self.topical_bm25(prepared)
            topical = within_scope & (topical_scores > 0) & (topical_ranks <= TOPIC_RANK_LIMIT)
            scope_count = int(np.count_nonzero(within_scope[original]))
            topic_count = int(np.count_nonzero(topical[original]))
            covered = topical
            if policy.preserve_scope_coverage:
                scope_slots = min(
                    policy.replacements, max(0, 3 - scope_count),
                    np.count_nonzero(~within_scope[original[policy.protected:]]),
                    np.count_nonzero(within_scope & outside),
                )
                if np.count_nonzero(topical & outside) < scope_slots:
                    covered = within_scope
            metadata = {
                "metadata_coverage": scope_count, "topic_coverage": topic_count,
                "used_topic_coverage": covered is topical,
            }
        count = int(np.count_nonzero(covered[original]))
        weakest = [row for row in original[policy.protected:] if not covered[row]]
        limit = min(policy.replacements, 3 - count, len(weakest))
        if limit <= 0:
            return [], set(), {}, metadata

        eligible = np.flatnonzero(covered & outside)
        scores = base[eligible]
        paths = {}
        if policy.focal_weight and prepared["focal_tokens"]:
            _, ranks = self.topical_bm25(prepared)
            focal = 13.0 / (12 + ranks[eligible])
            scores = (
                (1 - policy.focal_weight) * prepared["fusion"][eligible]
                + policy.focal_weight * focal + scope[eligible]
            )
            metadata["focal_tokens"] = prepared["focal_tokens"]
        elif method == "hybrid_scope_intent":
            patterns = [(name, document) for name, query, document in INTENT_PATTERNS
                        if re.search(query, prepared["question"], re.IGNORECASE)]
            if patterns:
                shortlist = np.lexsort((eligible, -scores))[:32]
                eligible, scores = eligible[shortlist], scores[shortlist]
                matches = [any(re.search(pattern, self.texts[row], re.IGNORECASE) for _, pattern in patterns)
                           for row in eligible]
                scores = scores + 0.22 * np.asarray(matches)
                metadata["matched_intents"] = [name for name, _ in patterns]
        elif method == "hybrid_scope_reply":
            paths = self.graph.expand(original[:6], prepared["cosine"], self.config)
            bonuses = [0.20 / len(paths[row][1]) if row in paths else 0.0 for row in eligible]
            scores = scores + np.asarray(bonuses)

        order = np.lexsort((eligible, -scores))
        additions = eligible[order[:limit]].tolist()
        removed = set(weakest[-len(additions):]) if additions else set()
        return additions, removed, paths, metadata

    def detail(self, prepared, row, paths=None):
        graph = self.graph
        item = {
            "message_id": graph.ids[row],
            "group": graph.groups[row],
            "author": graph.speakers[row],
            "bm25_rank": int(prepared["lexical_rank"][row]),
            "dense_rank": int(prepared["dense_rank"][row]),
            "fusion_score": float(prepared["fusion"][row]),
            "scope_bonus": float(prepared["scope"][row]),
        }
        if paths and row in paths:
            seed, path = paths[row]
            item["reply_path"] = {
                "seed": graph.ids[seed],
                "hops": [{"message_id": graph.ids[i], "direction": direction} for i, direction in path],
            }
        return item

    def rank(self, prepared, method, k):
        lexical, dense = prepared["lexical"], prepared["dense"]
        base = prepared["fusion"] + prepared["scope"]
        original = lexical[:k]
        pool = set(lexical[:32]) | set(dense[:32])
        paths = {}
        if method == "hybrid_reply":
            paths = self.graph.expand(list(dict.fromkeys(lexical[:6] + dense[:4])), prepared["cosine"], self.config)
            pool.update(paths)
        candidates = sorted(
            pool, key=lambda i: (-float(base[i]) - (0.12 / len(paths[i][1]) if i in paths else 0.0), i)
        )

        metadata = {}
        if method in SCOPE_METHODS:
            additions, removed, paths, metadata = self.scope_additions(prepared, base, original, method)
            selected = [i for i in original if i not in removed] + additions
            candidates = list(dict.fromkeys(candidates + additions))
        else:
            anchors = original[:ANCHOR_COUNTS[method]]
            selected = (anchors + [i for i in candidates if i not in anchors])[:k]

        return selected, {
            "baseline_message_ids": [self.graph.ids[i] for i in original],
            "scope": {**prepared["intent"], **metadata},
            "candidates": [self.detail(prepared, i, paths) for i in dict.fromkeys(candidates[:32] + selected)],
            "selected": [self.detail(prepared, i, paths) for i in selected],
        }
