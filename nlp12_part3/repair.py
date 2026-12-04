"""Target observed revision, timing and evidence-coverage failures."""

import re
from collections import Counter
from datetime import datetime, timedelta

import numpy as np


DATE_ANNOTATION_METHODS = ("repair_resolved_date", "repair_update_resolved_date")
SCOPE_UPDATE_METHOD = "repair_update_scope"
REPAIR_METHODS = ("repair_update", "repair_date", "repair_coverage", "repair_priority", SCOPE_UPDATE_METHOD,
                  *DATE_ANNOTATION_METHODS)
UPDATE_QUESTION = re.compile(
    r"\b(?:current(?:ly)?|latest|most recent|new approach|updated?|revised|no longer|now|what approach)\b",
    re.IGNORECASE,
)
DATE_QUESTION = re.compile(
    r"\b(?:when|what day|which day|what date|which date|target date|deadlines?|yyyy-mm-dd)\b",
    re.IGNORECASE,
)
DATE_TEXT = re.compile(
    r"\b(?:20\d{2}-\d{2}-\d{2}|(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+\d{1,2})\b",
    re.IGNORECASE,
)
RELATIVE_DATE = re.compile(
    r"\b(?:today|tomorrow|by (?:end of day|eod|cob|monday|tuesday|wednesday|thursday|friday|saturday|sunday))\b",
    re.IGNORECASE,
)
CONDITIONAL_QUESTION = re.compile(
    r"\b(?:block(?:ed|er|ing)?|dependenc(?:y|ies)|prerequisites?|conditions?|requires?|required|until)\b",
    re.IGNORECASE,
)
CONDITION_TEXT = re.compile(
    r"\b(?:(?:block(?:ed|ing)?|wait|hold|keep)[^.!?]{0,100}(?:until|unless|pending)"
    r"|prerequisite|must (?:include|cover|specify)|only (?:after|if))\b",
    re.IGNORECASE,
)
MULTIPLE_REQUIREMENTS = re.compile(r"\b(?:and|both|including|requirements?|criteria|which roles|which teams)\b", re.IGNORECASE)
IGNORED_TERMS = set(
    "a an am are and as at be before by day date deadline did do does for from how i in is it me my of on or "
    "only during approach phase should that the their to was were what when where which who will with yyyy mm dd".split()
)


def relative_date_annotation(message, question):
    if not DATE_QUESTION.search(question):
        return ""
    relative = set(re.findall(r"\b(?:today|tomorrow|yesterday)\b", message.get("content") or "", re.IGNORECASE))
    relative = {word.casefold() for word in relative}
    if not relative:
        return ""
    try:
        date = datetime.fromisoformat(message.get("timestamp") or "").date()
    except (TypeError, ValueError):
        return ""
    offsets = {"yesterday": -1, "today": 0, "tomorrow": 1}
    entries = [f"{word} = {date + timedelta(days=days)}" for word, days in offsets.items() if word in relative]
    return "\n[Calendar dates from this message's timestamp (" + ", ".join(entries) + ")]"


class EvidenceRepairs:
    def __init__(self, hybrid):
        self.hybrid = hybrid
        self.graph = hybrid.graph

    def focus_terms(self, prepared):
        query = prepared["question"]
        words = set(prepared["focal_tokens"] or self.hybrid.tokenize(query)) - IGNORED_TERMS
        idf = self.hybrid.bm25.idf
        return set(sorted(words, key=lambda word: (-idf.get(word, 0), word))[:8])

    def scope_allowed(self, prepared, row, selected):
        if prepared["scope_max"] > 0:
            return prepared["scope"][row] >= prepared["scope_max"]
        anchored_groups = {self.graph.groups[i] for i in selected[:4]}
        return self.graph.groups[row] in anchored_groups

    def ranked_pool(self, prepared, selected):
        near = np.flatnonzero((prepared["lexical_rank"] <= 128) | (prepared["dense_rank"] <= 80))
        score = prepared["fusion"] + prepared["scope"]
        return [row for row in sorted(near.tolist(), key=lambda i: (-score[i], i))
                if row not in selected and self.scope_allowed(prepared, row, selected)]

    def last_unprotected(self, prepared, selected):
        original = set(prepared["lexical"][:len(selected)])
        return next((row for row in reversed(selected[6:]) if row in original), None)

    def update(self, prepared, selected):
        if not UPDATE_QUESTION.search(prepared["question"]):
            return None
        graph = self.graph
        seeds = list(dict.fromkeys(selected[:6] + prepared["dense"][:8]))
        hops = self.hybrid.config.max_hops
        paths = graph.expand(seeds, prepared["cosine"], self.hybrid.config)
        choices = []
        for proposed in paths:
            lexical, dense = prepared["lexical_rank"][proposed], prepared["dense_rank"][proposed]
            implicit_consensus = prepared["scope_max"] == 0 and max(lexical, dense) <= 80
            if min(lexical, dense) > 160 or not (self.scope_allowed(prepared, proposed, selected) or implicit_consensus):
                continue
            parents = [seed for seed in seeds if graph.is_later_revision(seed, proposed, hops)]
            if parents and proposed in selected:
                return None
            for prior in parents:
                outdated = prior if prior in selected else self.last_unprotected(prepared, selected)
                if outdated is not None:
                    score = prepared["fusion"][proposed] + prepared["scope"][proposed]
                    choices.append((proposed, prior, outdated, score))
        if not choices:
            return None
        row, prior, outdated, _ = max(choices, key=lambda item: (item[3], -item[0]))
        path = []
        cursor = row
        while cursor != prior:
            path.append(graph.ids[cursor])
            cursor = graph.parents[cursor]
        return row, outdated, {
            "reason": "same_speaker_revision", "reply_chain": [graph.ids[prior], *reversed(path)],
            "supersedes_selected": prior in selected,
        }

    def date(self, prepared, selected):
        if not DATE_QUESTION.search(prepared["question"]):
            return None
        text, graph = self.hybrid.texts, self.graph
        focus = self.focus_terms(prepared)

        def anchor(row):
            if not self.scope_allowed(prepared, row, selected):
                return 0
            if focus and not focus.intersection(self.hybrid.tokenize(text[row])):
                return 0
            if DATE_TEXT.search(text[row]):
                return 2
            return int(bool(graph.timestamps[row] and RELATIVE_DATE.search(text[row])))

        existing = [anchor(row) for row in selected]
        if 2 in existing or sum(existing) >= 2:
            return None
        remove = self.last_unprotected(prepared, selected)
        if remove is None:
            return None
        pool = [(row, anchor(row)) for row in self.ranked_pool(prepared, selected)]
        choices = [(row, strength) for row, strength in pool if strength]
        if not choices:
            return None
        row, strength = max(choices, key=lambda item: (
            prepared["fusion"][item[0]] + prepared["scope"][item[0]] + 0.10 * item[1], -item[0],
        ))
        return row, remove, {"reason": "date_anchor", "anchor_type": "absolute" if strength == 2 else "relative"}

    def coverage(self, prepared, selected):
        question = prepared["question"]
        conditional = bool(CONDITIONAL_QUESTION.search(question))
        if not conditional and not MULTIPLE_REQUIREMENTS.search(question):
            return None
        texts = self.hybrid.texts
        focus = self.focus_terms(prepared)
        token_matches = {row: focus.intersection(self.hybrid.tokenize(texts[row])) for row in selected}
        frequencies = Counter(word for matched in token_matches.values() for word in matched)
        original = set(prepared["lexical"][:len(selected)])
        conditions = {row for row in selected if CONDITION_TEXT.search(texts[row])
                      and token_matches[row] and self.scope_allowed(prepared, row, selected)}
        choices = []
        for row in self.ranked_pool(prepared, selected):
            present = focus.intersection(self.hybrid.tokenize(texts[row]))
            if not present:
                continue
            novel = present - frequencies.keys()
            explicit = conditional and not conditions and bool(CONDITION_TEXT.search(texts[row]))
            if not (novel or explicit):
                continue
            remove = next((
                old for old in reversed(selected[6:])
                if old in original and conditions != {old}
                and all(frequencies[word] > 1 or word in present for word in token_matches[old])
            ), None)
            if remove is not None:
                score = prepared["fusion"][row] + prepared["scope"][row] + 0.10 * len(novel) + 0.18 * explicit
                choices.append((row, remove, score, novel, explicit))
        if not choices:
            return None
        row, remove, _, novel, explicit = max(choices, key=lambda item: (item[2], -item[0]))
        return row, remove, {"reason": "evidence_coverage", "new_terms": sorted(novel), "condition": explicit}

    def prioritize(self, prepared, selected):
        question = prepared["question"]
        conditional = bool(CONDITIONAL_QUESTION.search(question))
        temporal = bool(DATE_QUESTION.search(question))
        focus = self.focus_terms(prepared)
        if not focus or not (conditional or temporal or prepared["intent"]["speakers"] or MULTIPLE_REQUIREMENTS.search(question)):
            return None
        scores = {}
        for row in selected:
            text = self.hybrid.texts[row]
            matched = focus.intersection(self.hybrid.tokenize(text))
            cue = bool((conditional and CONDITION_TEXT.search(text)) or (
                temporal and (DATE_TEXT.search(text) or (self.graph.timestamps[row] and RELATIVE_DATE.search(text)))
            ))
            if matched and self.scope_allowed(prepared, row, selected):
                scores[row] = 0.45 * len(matched) / len(focus) + prepared["scope"][row] + 0.35 * cue
        if not scores:
            return None
        best = max(selected, key=lambda i: scores.get(i, 0.0))
        if best == selected[0] or scores[best] - scores.get(selected[0], 0.0) < 0.20:
            return None
        return best

    def rank(self, prepared, method, k):
        scope_method = "hybrid_scope_budget_topic" if method == SCOPE_UPDATE_METHOD else "hybrid_scope_query"
        selected, trace = self.hybrid.rank(prepared, scope_method, k)
        if method == SCOPE_UPDATE_METHOD:
            method = "repair_update"
        if method in DATE_ANNOTATION_METHODS:
            trace["presentation"] = "relative_date_annotation"
            if method == "repair_resolved_date":
                return selected, trace
            method = "repair_update"
        if method == "repair_priority":
            promote = self.prioritize(prepared, selected)
            if promote is not None:
                index = selected.index(promote)
                selected.insert(0, selected.pop(index))
                trace["selected"].insert(0, trace["selected"].pop(index))
                trace["repair"] = {"reason": "direct_evidence_order", "promoted": self.graph.ids[promote], "old_rank": index + 1}
            return selected, trace
        find = {"repair_update": self.update, "repair_date": self.date, "repair_coverage": self.coverage}[method]
        proposal = find(prepared, selected)
        if proposal is None:
            return selected, trace
        row, remove, metadata = proposal
        position = selected.index(remove)
        if method == "repair_update" and metadata["supersedes_selected"]:
            selected[position] = row
        else:
            selected.pop(position)
            selected.insert(0 if method == "repair_update" else len(selected), row)
        entry = self.hybrid.detail(prepared, row)
        observed = {item["message_id"]: item for item in trace["selected"]}
        observed[entry["message_id"]] = entry
        trace["selected"] = [observed[self.graph.ids[i]] for i in selected]
        if all(item["message_id"] != entry["message_id"] for item in trace["candidates"]):
            trace["candidates"].append(entry)
        trace["repair"] = {**metadata, "added": self.graph.ids[row], "removed": self.graph.ids[remove]}
        return selected, trace
