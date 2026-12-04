"""Candidate upgrades that preserve lexical anchors or target missing context."""

import re
from dataclasses import dataclass, replace

import numpy as np

from .evidence import EVIDENCE_METHODS, EVIDENCE_REFERENCE, rank_evidence
from .retrieval import FIRST_PERSON, USER_ID, normalized_phrase
from .scope_ablation import (
    SCOPE_DEDUP, SCOPE_FIRST, SCOPE_RELATION, SCOPE_TAIL,
    rank_reference_tail, rank_with_fact_dedup, relation_bonus, scope_only_ranks, topic_scores,
)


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
for method in (SCOPE_FIRST, SCOPE_RELATION, SCOPE_DEDUP):
    SCOPE_POLICIES[method] = SCOPE_POLICIES[EVIDENCE_REFERENCE]
SCOPE_METHODS = tuple(SCOPE_POLICIES)
ANCHOR_COUNTS = {"hybrid_fusion": 0, "hybrid_anchor": 6, "hybrid_reply": 4}
GROUP_ABLATION_WEIGHTS = {"hybrid_group_content": 0.0, "hybrid_group_bonus": 0.10}
GROUP_ABLATION_POOL_DEPTH = 32
GROUP_ABLATION_PROTECTED = 5
GROUP_ABLATION_REPLACEMENTS = 3
HYBRID_METHODS = (*ANCHOR_COUNTS, *SCOPE_METHODS, *GROUP_ABLATION_WEIGHTS, *EVIDENCE_METHODS, SCOPE_TAIL)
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
            "lexical": lexical_order[:GROUP_ABLATION_POOL_DEPTH].tolist(),
            "dense": dense_order[:GROUP_ABLATION_POOL_DEPTH].tolist(), "cosine": dense,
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
        topical_ranks = None
        if policy.topical_coverage:
            topical_scores, topical_ranks = self.topical_bm25(prepared)
            if method == SCOPE_FIRST:
                topical_ranks = scope_only_ranks(topical_scores, within_scope)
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
            if method == SCOPE_FIRST:
                metadata["scope_only_candidate_count"] = int(np.count_nonzero(within_scope))
        count = int(np.count_nonzero(covered[original]))
        weakest = [row for row in original[policy.protected:] if not covered[row]]
        limit = min(policy.replacements, 3 - count, len(weakest))
        if limit <= 0:
            return [], set(), {}, metadata

        eligible = np.flatnonzero(covered & outside)
        scores = base[eligible]
        paths = {}
        if policy.focal_weight and (prepared["focal_tokens"] or method == SCOPE_FIRST):
            ranks = topical_ranks if topical_ranks is not None else self.topical_bm25(prepared)[1]
            scores = topic_scores(prepared, eligible, policy.focal_weight, ranks)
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

        limit = min(limit, len(eligible))
        removed = set(weakest[-limit:]) if limit else set()
        if method == SCOPE_DEDUP and limit:
            retained = [row for row in original if row not in removed]
            additions, penalties = rank_with_fact_dedup(self, eligible, scores, retained, limit)
            metadata["dedup_penalties"] = penalties
        else:
            if method == SCOPE_RELATION and limit:
                bonus, wanted = relation_bonus(self, prepared["question"], eligible)
                scores = scores + bonus
                metadata["requested_relations"] = wanted
            order = np.lexsort((eligible, -scores))
            additions = eligible[order[:limit]].tolist()
            if method == SCOPE_RELATION and limit:
                metadata["relation_bonuses"] = {
                    self.graph.ids[eligible[index]]: float(bonus[index]) for index in order[:limit]
                }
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

    def rank_group_ablation(self, prepared, method, k):
        if "group_ablation" not in prepared:
            pool = sorted(set(prepared["lexical"]) | set(prepared["dense"]))
            topic_bm25, topic_ranks = self.topical_bm25(prepared)
            topics = {row: 13.0 / (12 + int(topic_ranks[row])) if topic_bm25[row] > 0 else 0.0 for row in pool}
            topics_by_group = {}
            for row, score in topics.items():
                topics_by_group.setdefault(self.graph.groups[row], []).append(score)
            group_scores = {}
            for group, scores in topics_by_group.items():
                top_two = sorted(scores, reverse=True)[:2]
                group_scores[group] = sum(top_two) / len(top_two)
            prepared["group_ablation"] = pool, topics, group_scores

        pool, topics, group_scores = prepared["group_ablation"]
        weight = GROUP_ABLATION_WEIGHTS[method]
        scores = {row: float(prepared["fusion"][row]) + weight * group_scores[self.graph.groups[row]] for row in pool}

        def rank_key(row):
            return -scores[row], row

        ranked = sorted(pool, key=rank_key)
        original = prepared["lexical"][:k]
        anchors = original[:GROUP_ABLATION_PROTECTED]
        tail = [row for row in ranked if row not in anchors]
        tail_size = len(original) - len(anchors)
        # Reserve enough original tail messages to enforce the replacement limit.
        retained = [row for row in tail if row in original][:max(0, tail_size - GROUP_ABLATION_REPLACEMENTS)]
        fill = [row for row in tail if row not in retained][:tail_size - len(retained)]
        selected = anchors + sorted(retained + fill, key=rank_key)

        details = {row: {
            "message_id": self.graph.ids[row], "group": self.graph.groups[row],
            "bm25_rank": int(prepared["lexical_rank"][row]), "dense_rank": int(prepared["dense_rank"][row]),
            "content_score": float(prepared["fusion"][row]), "topic_score": topics[row], "score": scores[row],
        } for row in ranked}
        return selected, {
            "baseline_message_ids": [self.graph.ids[row] for row in original],
            "group_weight": weight, "group_scores": group_scores,
            "candidates": [details[row] for row in ranked],
            "selected": [details[row] for row in selected],
        }

    def rank(self, prepared, method, k):
        if method == SCOPE_TAIL:
            return rank_reference_tail(self, prepared, k, SCOPE_POLICIES[EVIDENCE_REFERENCE])
        if method in EVIDENCE_METHODS:
            return rank_evidence(self, prepared, method, k)
        if method in GROUP_ABLATION_WEIGHTS:
            return self.rank_group_ablation(prepared, method, k)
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
