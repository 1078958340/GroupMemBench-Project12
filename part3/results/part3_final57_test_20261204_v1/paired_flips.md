# Paired official judgment changes

Rows appear when the 57 version differs from at least one baseline. Evidence differences are relative to BM25, followed by links to the original answers and scores.

| Domain / question | BM25 | Dense | 57 version | 57 added vs. BM25 | 57 removed vs. BM25 | Raw records |
| --- | --- | --- | --- | --- | --- | --- |
| Finance `multi_hop_42` | correct | wrong | correct | — | — | [BM25](arms/bm25/Finance/bm25__multi_hop.jsonl) · [Dense](arms/dense/Finance/dense__multi_hop.jsonl) · [57 version](arms/hybrid_scope_budget_topic/Finance/hybrid_scope_budget_topic__multi_hop.jsonl) |
| Finance `term_ambiguity_12` | correct | wrong | wrong | Msg_22177 | Msg_23417 | [BM25](arms/bm25/Finance/bm25__term_ambiguity.jsonl) · [Dense](arms/dense/Finance/dense__term_ambiguity.jsonl) · [57 version](arms/hybrid_scope_budget_topic/Finance/hybrid_scope_budget_topic__term_ambiguity.jsonl) |
| Finance `term_ambiguity_45` | correct | wrong | correct | — | — | [BM25](arms/bm25/Finance/bm25__term_ambiguity.jsonl) · [Dense](arms/dense/Finance/dense__term_ambiguity.jsonl) · [57 version](arms/hybrid_scope_budget_topic/Finance/hybrid_scope_budget_topic__term_ambiguity.jsonl) |
| Finance `user_implicit_7` | correct | correct | wrong | Msg_5077 | Msg_4967 | [BM25](arms/bm25/Finance/bm25__user_implicit.jsonl) · [Dense](arms/dense/Finance/dense__user_implicit.jsonl) · [57 version](arms/hybrid_scope_budget_topic/Finance/hybrid_scope_budget_topic__user_implicit.jsonl) |
| Technology `abstention_39` | correct | wrong | correct | — | — | [BM25](arms/bm25/Technology/bm25__abstention.jsonl) · [Dense](arms/dense/Technology/dense__abstention.jsonl) · [57 version](arms/hybrid_scope_budget_topic/Technology/hybrid_scope_budget_topic__abstention.jsonl) |
| Technology `abstention_2` | wrong | correct | wrong | — | — | [BM25](arms/bm25/Technology/bm25__abstention.jsonl) · [Dense](arms/dense/Technology/dense__abstention.jsonl) · [57 version](arms/hybrid_scope_budget_topic/Technology/hybrid_scope_budget_topic__abstention.jsonl) |
| Technology `multi_hop_4` | wrong | correct | wrong | — | — | [BM25](arms/bm25/Technology/bm25__multi_hop.jsonl) · [Dense](arms/dense/Technology/dense__multi_hop.jsonl) · [57 version](arms/hybrid_scope_budget_topic/Technology/hybrid_scope_budget_topic__multi_hop.jsonl) |
| Technology `multi_hop_24` | correct | wrong | correct | — | — | [BM25](arms/bm25/Technology/bm25__multi_hop.jsonl) · [Dense](arms/dense/Technology/dense__multi_hop.jsonl) · [57 version](arms/hybrid_scope_budget_topic/Technology/hybrid_scope_budget_topic__multi_hop.jsonl) |
| Technology `term_ambiguity_31` | wrong | correct | wrong | — | — | [BM25](arms/bm25/Technology/bm25__term_ambiguity.jsonl) · [Dense](arms/dense/Technology/dense__term_ambiguity.jsonl) · [57 version](arms/hybrid_scope_budget_topic/Technology/hybrid_scope_budget_topic__term_ambiguity.jsonl) |
| Technology `user_implicit_13` | wrong | correct | wrong | — | — | [BM25](arms/bm25/Technology/bm25__user_implicit.jsonl) · [Dense](arms/dense/Technology/dense__user_implicit.jsonl) · [57 version](arms/hybrid_scope_budget_topic/Technology/hybrid_scope_budget_topic__user_implicit.jsonl) |
