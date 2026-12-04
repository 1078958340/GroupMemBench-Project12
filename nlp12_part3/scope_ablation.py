"""Independent changes to the scope-and-topic retriever."""

import calendar
import re
from datetime import date, timedelta

import numpy as np

from .evidence import (
    ABSOLUTE_DATE, EVIDENCE_REFERENCE, RELATIVE_DEADLINE, event_query, requested_cues, score_cues, substitutions,
)
from .repair import IGNORED_TERMS

SCOPE_TAIL = "hybrid_scope_tail57"
SCOPE_FIRST = "hybrid_scope_first"
SCOPE_RELATION = "hybrid_scope_relation"
SCOPE_DEDUP = "hybrid_scope_deduplicate"
SCOPE_ABLATIONS = (SCOPE_TAIL, SCOPE_FIRST, SCOPE_RELATION, SCOPE_DEDUP)
RELATION_WEIGHT = 0.25

OPEN_ASSERTION = re.compile(r"\b(?:tbd|not yet (?:known|decided|confirmed)|still (?:unclear|undecided)|"
                            r"(?:need|waiting) to (?:decide|confirm) (?:who|which|whether))\b", re.I)
OWNER_VALUE = re.compile(r"(?:\b(?:owned by|assigned to|owner\s*[:=]|responsible team\s*[:=])\s*(@?[\w-]+)"
                         r"|(@[\w-]+|User[_ -]?\d+|\b[A-Z][\w-]+)\s+(?:owns?\b|is responsible\b|"
                         r"will (?:post|confirm|sign|validate)\b))", re.I)
CONDITION_VALUE = re.compile(r"\b(only if|only after|unless|until|provided that|depends? on)\s+([^.!?;\n,]+)", re.I)
MONTHS = {name.lower(): month for month, name in enumerate(calendar.month_abbr) if name}
WEEKDAYS = {name[:3].lower(): day for day, name in enumerate(calendar.day_name)}


def topic_scores(prepared, rows, weight, ranks):
    fusion = prepared["fusion"][rows]
    scope = prepared["scope"][rows]
    if ranks is None:
        return fusion + scope
    focal = 13.0 / (12 + ranks[rows])
    return (1 - weight) * fusion + weight * focal + scope


def scope_only_ranks(scores, within_scope):
    rows = np.flatnonzero(within_scope)
    ordered = rows[np.lexsort((rows, -scores[rows]))]
    ranks = np.full(len(scores), len(scores) + 1, dtype=np.int32)
    ranks[ordered] = np.arange(1, len(ordered) + 1)
    return ranks


def rank_reference_tail(hybrid, prepared, k, policy):
    reference, trace = hybrid.rank(prepared, EVIDENCE_REFERENCE, k)
    pool = sorted(set(prepared["lexical"] + prepared["dense"] + reference))
    row_to_offset = {row: offset for offset, row in enumerate(pool)}
    ranks = hybrid.topical_bm25(prepared)[1] if prepared["focal_tokens"] else None
    scores = topic_scores(prepared, pool, policy.focal_weight, ranks)
    chosen, swaps = substitutions([row_to_offset[row] for row in reference], scores, None, 0.0)
    result = [pool[offset] for offset in chosen]
    mids = hybrid.graph.ids
    trace["candidates"] = [hybrid.detail(prepared, row) for row in pool]
    trace["selected"] = [hybrid.detail(prepared, row) for row in result]
    trace["ablation"] = {
        "start_message_ids": [mids[row] for row in reference],
        "swaps": [
            {"position": position + 1, "removed": mids[pool[old]], "added": mids[pool[new]], "gain": change["gain"]}
            for position, old, new, change in swaps
        ],
    }
    return result, trace


def relation_bonus(hybrid, question, rows):
    tokens, body = event_query(question, hybrid.tokenize)
    wanted = requested_cues(body)
    terms = sorted(set(tokens), key=lambda token: (-hybrid.bm25.idf.get(token, 0.0), token))[:10]
    raw = {term: max(1.0, hybrid.bm25.idf.get(term, 0.0)) for term in terms}
    total = sum(raw.values())
    weights = {term: value / total for term, value in raw.items()}
    if not terms or not wanted:
        return np.zeros(len(rows)), wanted
    bonuses = []
    for row in rows:
        clauses = re.split(r"(?<=[.!?])\s+|\n+", hybrid.texts[row])
        statements = "\n".join(clause for clause in clauses if not clause.rstrip().endswith("?")
                               and not OPEN_ASSERTION.search(clause))
        cues = score_cues(statements, bool(hybrid.graph.timestamps[row]), wanted, set(terms), weights, hybrid.tokenize)
        bonuses.append(RELATION_WEIGHT * max(cues))
    return np.asarray(bonuses), wanted


def date_values(text, timestamp):
    try:
        stamp = date.fromisoformat(timestamp[:10])
    except ValueError:
        stamp = None
    values = set()
    for match in ABSOLUTE_DATE.finditer(text):
        value = match.group().lower()
        if value[:4].isdigit():
            values.add(value)
            continue
        month = next((MONTHS[word[:3]] for word in value.split() if word[:3] in MONTHS), None)
        day = int(re.search(r"\d+", value).group())
        if month and 1 <= day <= 31:
            values.add(f"{stamp.year if stamp else 0:04}-{month:02}-{day:02}")
    if stamp:
        for match in RELATIVE_DEADLINE.finditer(text):
            value = match.group().lower()
            weekday = WEEKDAYS.get(value[:3])
            if weekday is not None:
                days = (weekday - stamp.weekday()) % 7
            elif value in ("tomorrow", "yesterday"):
                days = 1 if value == "tomorrow" else -1
            else:
                continue
            values.add((stamp + timedelta(days=days)).isoformat())
        if not values and re.search(r"\b(?:today|tonight|eod|cob|end of (?:the )?day)\b", text, re.I):
            values.add(stamp.isoformat())
    return values


def fact_values(text, timestamp, tokenize):
    owners = {
        re.sub(r"[\s_-]+", "", (left or right).lstrip("@").casefold()) for left, right in OWNER_VALUE.findall(text)
    } - {"i", "we", "he", "she", "they", "who", "what", "this", "that"}
    conditions = []
    for cue, condition in CONDITION_VALUE.findall(text):
        terms = set(tokenize(condition)) - IGNORED_TERMS
        if terms:
            polarity = (cue.casefold() == "unless", bool(terms & {"no", "not", "never", "without"}))
            numbers = {term for term in terms if any(character.isdigit() for character in term)}
            conditions.append((polarity, numbers, terms))
    return date_values(text, timestamp), owners, conditions


def adds_fact(candidate, prior):
    dates, owners, conditions = candidate
    previous_dates, previous_owners, previous_conditions = prior
    return bool(dates - previous_dates or owners - previous_owners or any(
        not any(polarity == old_polarity and numbers == old_numbers
                and len(terms & old_terms) / len(terms | old_terms) >= 0.70
                for old_polarity, old_numbers, old_terms in previous_conditions)
        for polarity, numbers, terms in conditions
    ))


def rank_with_fact_dedup(hybrid, eligible, scores, retained, limit):
    cached = {}
    graph = hybrid.graph
    threshold = hybrid.config.redundancy_threshold
    embeddings = hybrid.matrix[eligible]
    penalties = np.zeros(len(eligible))
    chosen = []
    trace = {}

    def facts(row):
        if row not in cached:
            cached[row] = fact_values(hybrid.texts[row], graph.timestamps[row], hybrid.tokenize)
        return cached[row]

    def compare_to(prior):
        similarities = embeddings @ hybrid.matrix[prior]
        for offset in np.flatnonzero(similarities > threshold):
            row = int(eligible[offset])
            if (graph.groups[row] == graph.groups[prior] and graph.phases[row] == graph.phases[prior]
                    and not adds_fact(facts(row), facts(prior))):
                penalty = hybrid.config.redundancy_weight * min(1.0, (float(similarities[offset]) - threshold) / (1 - threshold))
                penalties[offset] = max(penalties[offset], penalty)

    for prior in retained:
        compare_to(prior)
    for _ in range(limit):
        utility = scores - penalties
        utility[chosen] = -np.inf
        offset = int(np.argmax(utility))
        chosen.append(offset)
        mid = graph.ids[eligible[offset]]
        trace[mid] = float(penalties[offset])
        if len(chosen) < limit:
            compare_to(int(eligible[offset]))
    return eligible[chosen].tolist(), trace
