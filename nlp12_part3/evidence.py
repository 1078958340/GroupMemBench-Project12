"""Expand an evidence pool by the requested event, then compare bounded substitutions."""

import re

import numpy as np

from .repair import IGNORED_TERMS

EVIDENCE_POOL = "hybrid_evidence_pool"
EVIDENCE_RELEVANCE = "hybrid_evidence_relevance"
EVIDENCE_COMPLEMENT = "hybrid_evidence_complement"
EVIDENCE_METHODS = (EVIDENCE_POOL, EVIDENCE_RELEVANCE, EVIDENCE_COMPLEMENT)
EVIDENCE_REFERENCE = "hybrid_scope_budget_topic"
LOCAL_DEPTH = 32
PROTECTED = 5
REPLACEMENTS = 3

LEAD_IN = re.compile(
    r"^(?:based on|given|according to|using|in light of|considering)\b.+?,\s*"
    r"(?=(?:(?:on|by|at)\s+)?(?:what|which|when|who|how|where|why|is|was|did|does)\b)",
    re.IGNORECASE,
)
FORMAT = re.compile(
    r"\b(?:YYYY[-/_. ]?MM[-/_. ]?DD(?:T?HH(?::MM)?(?::SS)?Z?)?"
    r"|(?:MM[-/_. ]?DD|DD[-/_. ]?MM)[-/_. ]?YYYY|HH:MM(?::SS)?Z?|ISO\s*8601)\b",
    re.IGNORECASE,
)
TASK_STOP = IGNORED_TERMS | set(
    "about according after again along also any asked based being can could exact expected format had has have "
    "information into mentioned must need needed needs regarding requested shall specified specific text than "
    "this through timeline until upon use used using would yyyy yy mm dd hh ss ssz".split()
)
DATE_REQUEST = re.compile(
    r"(?:^\s*when\b|\band\s+(?:by\s+)?when\b|\b(?:what|which)\s+(?:(?:is|was)\s+the\s+)?"
    r"(?:(?:absolute|exact|calendar|specific)\s+)?"
    r"(?:date|day|time)\b|\b(?:deadlines?|cutoff date|target date|due date)\b)", re.IGNORECASE,
)
OWNER_REQUEST = re.compile(r"\b(?:who|which (?:teams?|roles?|people|person|owners?))\b", re.IGNORECASE)
CONDITION_REQUEST = re.compile(
    r"\b(?:under what|(?:what|which) (?:are the |is the )?(?:conditions?|prerequisites?|requirements?|blockers?)"
    r"|what (?:is |will be )?(?:blocking|required)|what must|until (?:what|when)|how long[^?]{0,100}\bblock(?:ed|ing)?)\b",
    re.IGNORECASE,
)
MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
WEEKDAY = r"(?:mon(?:day)?|tue(?:sday)?|wed(?:nesday)?|thu(?:rsday)?|fri(?:day)?|sat(?:urday)?|sun(?:day)?)"
ABSOLUTE_DATE = re.compile(
    rf"\b(?:20\d{{2}}-\d{{2}}-\d{{2}}|{MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?|\d{{1,2}}(?:st|nd|rd|th)?\s+{MONTH})\b",
    re.IGNORECASE,
)
RELATIVE_DEADLINE = re.compile(rf"\b(?:today|tomorrow|yesterday|tonight|eod|cob|end of (?:the )?day|{WEEKDAY})\b", re.IGNORECASE)
CONDITION = re.compile(
    r"\b(?:only (?:if|after|when)|blocked until|stay (?:blocked|open) until|until|unless|provided that"
    r"|depends? (?:on|upon)|prerequisites?|must (?:include|cover|verify|confirm|specify))\b", re.IGNORECASE,
)
OWNER = re.compile(
    r"(?:@\w[^\n.!?;]{0,55}\b(?:owns?|will|should|must|to (?:post|confirm|sign|verify))\b"
    r"|\b(?:owns?|owned by|responsible for|assigned to|(?:primary|backup|designated) (?:owner|signer)|owner is)\b)",
    re.IGNORECASE,
)


def event_query(question, tokenize):
    body = FORMAT.sub(" ", LEAD_IN.sub("", question))
    stop = TASK_STOP - {"it"} if re.search(r"\bIT\b", body) else TASK_STOP
    tokens = [token for token in tokenize(body) if token not in stop]
    return tokens, body


def requested_cues(body):
    checks = {"date": DATE_REQUEST, "condition": CONDITION_REQUEST, "owner": OWNER_REQUEST}
    return [name for name, pattern in checks.items() if pattern.search(body)]


def prepare_pool(hybrid, prepared, k):
    tokens, body = event_query(prepared["question"], hybrid.tokenize)
    lexical = hybrid.bm25.get_scores(tokens)
    order = np.argsort(-lexical, kind="stable")
    ranks = np.empty(len(order), dtype=np.int32)
    ranks[order] = np.arange(1, len(order) + 1)
    local = order[:LOCAL_DEPTH].tolist() if tokens else []
    reference, _ = hybrid.rank(prepared, EVIDENCE_REFERENCE, k)
    sources = {"bm25": prepared["lexical"], "e5": prepared["dense"], "scope_reference": reference, "event_bm25": local}
    pool = sorted(set().union(*sources.values()))
    local_score = np.where(lexical[pool] > 0, 13.0 / (12 + ranks[pool]), 0.0)
    relevance = 0.65 * prepared["fusion"][pool] + 0.35 * local_score + prepared["scope"][pool]
    return pool, sources, ranks[pool], relevance, tokens, requested_cues(body)


def score_cues(text, has_timestamp, wanted, terms, weights, tokenize):
    if not wanted or not terms:
        return [0.0] * len(wanted)
    best = dict.fromkeys(wanted, 0.0)
    for clause in re.split(r"[!?\n]+|\.\s+", text):
        matched = terms.intersection(tokenize(clause))
        if len(matched) < min(2, len(terms)):
            continue
        overlap = sum(weight for token, weight in weights.items() if token in matched)
        if "date" in best:
            if ABSOLUTE_DATE.search(clause):
                best["date"] = max(best["date"], overlap)
            elif has_timestamp and RELATIVE_DEADLINE.search(clause):
                best["date"] = max(best["date"], overlap * 0.90)
        if "condition" in best and CONDITION.search(clause):
            best["condition"] = max(best["condition"], overlap)
        if "owner" in best and OWNER.search(clause):
            best["owner"] = max(best["owner"], overlap)
    return list(best.values())


def evidence_features(hybrid, pool, query, wanted):
    idf = hybrid.bm25.idf
    terms = sorted({token for token in query if token in idf}, key=lambda token: (-idf[token], token))[:10]
    raw_weights = [max(1.0, idf[token]) for token in terms]
    total = sum(raw_weights)
    weights = {token: value / total for token, value in zip(terms, raw_weights, strict=True)}
    term_set = set(terms)
    topic = np.asarray([
        [weights[token] if token in match else 0.0 for token in terms]
        for match in (term_set.intersection(hybrid.tokenize(hybrid.texts[row])) for row in pool)
    ], dtype=float)
    cues = np.asarray([
        score_cues(hybrid.texts[row], bool(hybrid.graph.timestamps[row]), wanted, term_set, weights, hybrid.tokenize)
        for row in pool
    ], dtype=float)
    embeddings = hybrid.matrix[pool]
    threshold = hybrid.config.redundancy_threshold
    duplicate = np.clip((embeddings @ embeddings.T - threshold) / (1 - threshold), 0.0, 1.0)
    return topic, cues, duplicate


def substitutions(selected, relevance, features, redundancy_weight):
    selected = list(selected)
    edits = []
    zeros = np.zeros_like(relevance)
    for _ in range(REPLACEMENTS):
        best_gain = 1e-12
        best = None
        for position in range(PROTECTED, len(selected)):
            old = selected[position]
            others = selected[:position] + selected[position + 1:]
            if features is None:
                topic_gain, cue_gain, penalty = zeros, zeros, zeros
            else:
                topic, cues, duplicate = features
                topic_gain = 0.10 * np.maximum(topic - topic[others].max(axis=0), 0.0).sum(axis=1)
                cue_gain = 0.30 * np.maximum(cues - cues[others].max(axis=0), 0.0).sum(axis=1)
                penalty = redundancy_weight * duplicate[:, others].max(axis=1)
            utility = relevance + topic_gain + cue_gain - penalty
            gains = utility - utility[old]
            gains[selected] = -np.inf
            new = int(np.argmax(gains))
            if gains[new] <= best_gain:
                continue
            best_gain = float(gains[new])
            best = (position, old, new, {
                "gain": best_gain,
                "relevance_delta": float(relevance[new] - relevance[old]),
                "topic_delta": float(topic_gain[new] - topic_gain[old]),
                "cue_delta": float(cue_gain[new] - cue_gain[old]),
                "redundancy_delta": float(penalty[new] - penalty[old]),
            })
        if best is None:
            break
        position, old, new, delta = best
        selected[position] = new
        edits.append((position, old, new, delta))
    return selected, edits


def rank_evidence(hybrid, prepared, method, k):
    cached = prepared.setdefault("evidence_pools", {})
    if k not in cached:
        cached[k] = prepare_pool(hybrid, prepared, k)
    pool, sources, local_ranks, relevance, tokens, wanted = cached[k]
    offsets = {row: index for index, row in enumerate(pool)}
    ids = hybrid.graph.ids
    original = prepared["lexical"][:k]
    edits = []
    features = None
    if method == EVIDENCE_POOL:
        selected = sources["scope_reference"]
    else:
        if method == EVIDENCE_COMPLEMENT:
            features = evidence_features(hybrid, pool, tokens, wanted)
        chosen, edits = substitutions(
            [offsets[row] for row in original], relevance, features, hybrid.config.redundancy_weight,
        )
        selected = [pool[index] for index in chosen]

    candidates = {}
    for index, row in enumerate(pool):
        item = hybrid.detail(prepared, row)
        item.update(event_bm25_rank=int(local_ranks[index]), relevance=float(relevance[index]))
        if features is not None:
            item["event_cues"] = {name: float(score) for name, score in zip(wanted, features[1][index], strict=True) if score > 0}
        candidates[row] = item
    return selected, {
        "baseline_message_ids": [ids[row] for row in original],
        "event_tokens": tokens, "requested_cues": wanted,
        "candidate_sources": {name: [ids[row] for row in rows] for name, rows in sources.items()},
        "candidates": [candidates[row] for row in sorted(pool, key=lambda row: (-relevance[offsets[row]], row))],
        "selected": [candidates[row] for row in selected],
        "swaps": [
            {"position": position + 1, "removed": ids[pool[old]], "added": ids[pool[new]], **delta}
            for position, old, new, delta in edits
        ],
    }
