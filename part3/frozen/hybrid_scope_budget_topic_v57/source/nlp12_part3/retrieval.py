"""Rank chat messages on the same row order as the official passage cache."""

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass

import numpy as np


METHODS = ("bm25", "dense", "dense_rerank", "reply_rerank", "reply_set")
FIRST_PERSON = re.compile(r"\b(?:i|me|my|mine|myself)\b", re.IGNORECASE)
USER_ID = re.compile(r"\buser[_ -]?(\d+)\b", re.IGNORECASE)
REVISION_CUE = re.compile(r"\b(?:revis(?:e|ed|es|ion)|corrected|correction|updat(?:e|ed)|replac(?:e|ed)|instead of)\b", re.IGNORECASE)


@dataclass(frozen=True)
class RetrievalConfig:
    pool_size: int = 20
    seed_count: int = 10
    max_hops: int = 2
    max_children: int = 4
    speaker_weight: float = 0.12
    group_weight: float = 0.10
    reply_weight: float = 0.18
    revision_weight: float = 0.0
    redundancy_weight: float = 0.18
    redundancy_threshold: float = 0.88

    def __post_init__(self):
        if not 1 <= self.seed_count <= self.pool_size:
            raise ValueError("seed_count must be between one and pool_size")
        if self.max_hops not in (1, 2) or self.max_children < 1:
            raise ValueError("Use one or two reply hops and a positive child limit")
        weights = (
            self.speaker_weight, self.group_weight, self.reply_weight,
            self.revision_weight, self.redundancy_weight,
        )
        if any(not math.isfinite(weight) or weight < 0 for weight in weights):
            raise ValueError("Weights must be finite and nonnegative")
        if not 0 <= self.redundancy_threshold < 1:
            raise ValueError("redundancy_threshold must be in [0, 1)")


def normalized_phrase(text):
    text = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", text)
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


class ReplyGraph:
    def __init__(self, messages):
        self.ids = [message["msg_node"] for message in messages]
        self.groups = [message["_channel"] for message in messages]
        self.speakers = [str(message.get("author") or "").casefold() for message in messages]
        self.timestamps = [str(message.get("timestamp") or "") for message in messages]
        self.revision_cues = [bool(REVISION_CUE.search(str(message.get("content") or ""))) for message in messages]
        self.phases = [normalized_phrase(message.get("phase_name") or "") for message in messages]
        self.group_names = {group: normalized_phrase(group) for group in set(self.groups)}
        rows = {(group, mid): index for index, (group, mid) in enumerate(zip(self.groups, self.ids))}
        if len(rows) != len(messages):
            raise ValueError("Duplicate message ID within a conversation group")
        self.parents = {}
        self.children = defaultdict(list)
        self.stats = Counter()
        for index, message in enumerate(messages):
            parent = message.get("reply_to")
            if not parent:
                continue
            parent_row = rows.get((self.groups[index], parent))
            if parent_row is None or parent_row == index:
                self.stats["unresolved_replies"] += 1
                continue
            self.parents[index] = parent_row
            self.children[parent_row].append(index)
            self.stats["reply_edges"] += 1
        self.neighbors = [set(children) for children in (self.children.get(i, ()) for i in range(len(messages)))]
        for child, parent in self.parents.items():
            self.neighbors[child].add(parent)

    def expand(self, seeds, cosine, config):
        """Return the shortest retained path to each neighbor of each seed set."""
        paths = {}
        for seed in seeds:
            seen = {seed}
            frontier = [(seed, [])]
            for _ in range(config.max_hops):
                next_frontier = []
                for row, path in frontier:
                    neighbors = []
                    if row in self.parents:
                        neighbors.append((self.parents[row], "parent"))
                    children = sorted(self.children.get(row, ()), key=lambda i: (-cosine[i], i))
                    neighbors.extend((i, "child") for i in children[:config.max_children])
                    for other, direction in neighbors:
                        if other in seen:
                            continue
                        seen.add(other)
                        next_path = path + [(other, direction)]
                        next_frontier.append((other, next_path))
                        if other not in paths or len(next_path) < len(paths[other][1]):
                            paths[other] = (seed, next_path)
                frontier = next_frontier
        return paths

    def proximity(self, left, right, max_hops):
        if right in self.neighbors[left]:
            return 1.0
        if max_hops == 2 and self.neighbors[left].intersection(self.neighbors[right]):
            return 0.5
        return 0.0

    def is_later_revision(self, earlier, later, max_hops):
        if (not self.revision_cues[later] or not self.speakers[earlier]
                or self.speakers[earlier] != self.speakers[later]
                or not self.timestamps[earlier] or self.timestamps[later] <= self.timestamps[earlier]):
            return False
        cursor = later
        for _ in range(max_hops):
            cursor = self.parents.get(cursor)
            if cursor is None:
                return False
            if cursor == earlier:
                return True
        return False


class StructuredRetriever:
    def __init__(self, messages, embeddings, config):
        self.graph = ReplyGraph(messages)
        self.matrix = embeddings
        self.config = config

    def group_signal(self, semantic, question):
        graph = self.graph
        phrase = f" {normalized_phrase(question)} "
        explicit = {
            group for group, name in graph.group_names.items()
            if name and f" {name} " in phrase
        }
        if explicit:
            return {group: float(group in explicit) for group in graph.group_names}
        votes = Counter()
        for rank, row in enumerate(semantic, start=1):
            phase = graph.phases[row]
            phase_match = len(phase.split()) >= 2 and f" {phase} " in phrase
            votes[graph.groups[row]] += (1.0 + 0.5 * phase_match) / (rank + 4)
        # A weak prior when the question leaves its group implicit.
        peak = max(votes.values(), default=1.0)
        return {group: 0.5 * vote / peak for group, vote in votes.items()}

    def rank(self, embedding, question, asker, method, top_k=10):
        if method not in METHODS[1:]:
            raise ValueError(f"Unsupported dense method: {method}")
        graph, config = self.graph, self.config
        cosine = self.matrix @ embedding
        order = np.argsort(-cosine, kind="stable").tolist()
        if method == "dense":
            rows = order[:top_k]
            return rows, {
                "semantic_seed_ids": [graph.ids[i] for i in rows],
                "candidates": [{"message_id": graph.ids[i], "cosine": float(cosine[i])} for i in rows],
                "selected": [{"message_id": graph.ids[i], "score": float(cosine[i])} for i in rows],
            }

        seeds = order[:config.seed_count]
        pool = order[:config.pool_size]
        paths = {}
        expanded = set()
        if method in ("reply_rerank", "reply_set"):
            paths = graph.expand(seeds, cosine, config)
            seed_set = set(seeds)
            additions = sorted(
                paths.keys() - seed_set,
                key=lambda i: (-float(cosine[i]) - 0.01 / len(paths[i][1]), i),
            )[:config.pool_size - len(seeds)]
            expanded = set(additions)
            pool = seeds + additions
            seen = set(pool)
            pool.extend([i for i in order[:config.pool_size] if i not in seen][:config.pool_size - len(pool)])

        low, high = float(min(cosine[pool])), float(max(cosine[pool]))
        mentioned = {f"user_{match}" for match in USER_ID.findall(question)}
        if asker and FIRST_PERSON.search(question):
            mentioned.add(asker.casefold())
        group_signal = self.group_signal(order[:config.pool_size], question)
        base = {}
        candidates = []
        for row in pool:
            relevance = (float(cosine[row]) - low) / (high - low) if high > low else 1.0
            speaker = config.speaker_weight * (graph.speakers[row] in mentioned)
            group = config.group_weight * group_signal.get(graph.groups[row], 0.0)
            base[row] = relevance + speaker + group
            item = {
                "message_id": graph.ids[row],
                "group": graph.groups[row],
                "author": graph.speakers[row],
                "cosine": float(cosine[row]),
                "relevance": relevance,
                "speaker_bonus": speaker,
                "group_bonus": group,
                "static_score": base[row],
            }
            if row in expanded:
                seed, path = paths[row]
                item["reply_path"] = {
                    "seed": graph.ids[seed],
                    "hops": [{"message_id": graph.ids[i], "direction": direction} for i, direction in path],
                }
            candidates.append(item)

        chosen = []
        trace = []
        remaining = set(pool)
        novelty = np.zeros(len(pool), dtype=np.float64)
        proximity = np.zeros(len(pool), dtype=np.float64)
        revisions = np.zeros(len(pool), dtype=np.float64)
        pool_index = {row: i for i, row in enumerate(pool)}
        pool_matrix = self.matrix[pool]
        for _ in range(min(top_k, len(pool))):
            def utility(row):
                offset = pool_index[row]
                bonus = config.reply_weight * proximity[offset]
                revision = config.revision_weight * revisions[offset]
                penalty = config.redundancy_weight * novelty[offset]
                return base[row] + bonus + revision - penalty, bonus, revision, penalty

            row = min(remaining, key=lambda i: (-utility(i)[0], i))
            score, bonus, revision, penalty = utility(row)
            chosen.append(row)
            remaining.remove(row)
            trace.append({
                "message_id": graph.ids[row], "score": score, "static_score": base[row],
                "reply_bonus": bonus, "revision_bonus": revision, "redundancy_penalty": penalty,
            })
            if method == "reply_set" and remaining:
                similarities = pool_matrix @ self.matrix[row]
                threshold = config.redundancy_threshold
                duplicate = np.clip((similarities - threshold) / (1 - threshold), 0, 1)
                novelty = np.maximum(novelty, duplicate)
                proximity = np.maximum(proximity, [graph.proximity(row, i, config.max_hops) for i in pool])
                if config.revision_weight:
                    revisions = np.maximum(revisions, [graph.is_later_revision(row, i, config.max_hops) for i in pool])

        return chosen, {
            "semantic_seed_ids": [graph.ids[i] for i in seeds],
            "candidates": candidates,
            "selected": trace,
        }
