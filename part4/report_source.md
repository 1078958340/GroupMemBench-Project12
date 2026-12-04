# Speaker- and Group-Aware Memory for Multi-Party Conversations

AIAA 4051 Natural Language Processing · Project 12 · Fall 2026

## Abstract

Multi-party memory retrieval must recover both the statement and the conversational scope that makes it applicable. We reproduce lexical and dense retrieval on two GroupMemBench domains and review 768 baseline answers. We propose a scope-and-topic retriever that preserves five BM25 anchors and uses speaker, group and phase evidence to fill up to three tail slots. It achieves 57/128 on development and 90/256 on the matched analysis comparison, versus 82/256 for BM25 and 72/256 for Dense. {{test_sentence}} A case audit separates evidence recovery from answer and judge changes. The analysis comparison measures latency, token use and peak allocated GPU memory under the same ten-message budget.

## Motivation

In group chats, the same task label can appear in unrelated channels and the same speaker can discuss several blockers within one phase. Text similarity alone can retrieve a well-phrased but inapplicable statement. The question motivating this project is when explicit conversational scope helps retrieve the evidence needed to answer the user's particular question.

We evaluate three effects. First, does scope-aware selection improve judged QA relative to the two content baselines? Second, do the added messages recover directly supporting facts or simply raise metadata agreement? Third, what computation does the gain require at a fixed message budget?

## Related work

GroupMemBench [1] provides synthetic multi-channel histories and tests memory over six question categories. EverMemBench [2] studies longer collaborative histories with evolving decisions and cross-group context. We use GroupMemBench for all experiments and treat EverMemBench as related evaluation work.

BM25 [3] ranks by lexical evidence with term-frequency saturation and document-length normalization. E5 [4] maps questions and passages into a transferable embedding space. Reciprocal rank fusion [5] motivates combining comparisons on a rank scale. We use the fused score to choose scope-aware additions to a lexical anchor set.

The generator and judge use the same local Qwen3-8B checkpoint [6] in independent calls. Judge outcomes are paired with raw-message review, following the general need to characterize model-judge reliability [7].

<!-- page -->

## Benchmark and baseline reproduction

### Data and split

The primary data are the Finance and Technology solvability-filtered question sets and their complete multi-channel histories. A fixed seed-42, domain-and-type-stratified manifest assigns 128 questions to development, 256 to analysis and 43 to the formal test. The question sets are disjoint. Each split uses the corresponding domain's complete conversation corpus. This preserves the benchmark retrieval setting and makes the split a question-level evaluation rather than a split of conversation time.

### Baselines and reuse of upstream components

The lexical baseline uses the official tokenization and BM25 ranking over message bodies. The dense baseline uses E5-base-v2, the query and passage prefixes, masked mean pooling, L2 normalization and cosine similarity. In both baselines, author, role, channel, phase, timestamp and reply information are attached by the upstream formatter after selection.

We reuse GroupMemBench loading, message formatting, prompting and judge parsing. We implement local Qwen/E5 adapters, a deterministic split, retrieval traces, the scope-aware selector and reproducibility checks. Qwen3-8B and E5-base-v2 replace the upstream hosted models, so the reproduction is a local protocol comparison with the same tasks and scoring.

{{baseline_table}}

Part 1 used single-question Qwen generation. Part 3 makes a new same-batch comparison with all three methods. Those baselines are regenerated for the matched comparison, so their scores can differ from the original reproduction table.

### Scoring discipline

For an answer to earn credit, the original parser must read the independent judge's decision as correct. The denominator includes every submitted question, including unclear judgments. Averages are pooled by question across the two domains. Retrieval uses the question, benchmark asking user and corpus data. The reference answer appears in the judge input at scoring time.

<!-- page -->

## What went wrong in the baseline memories

We reviewed each Part 1 prediction against its question, reference and original messages where relevant. The 384 questions yield 768 reviewed predictions. A single reviewer assigned a binary outcome and one main error class when the answer failed. Equivalent wording was accepted if it preserved the requested facts and conditions. The raw answer, fixed judge output and review are all retained.

{{taxonomy_table}}

Review awarded 260 of 768 answers credit. The analysis baselines were 88/256 for BM25 and 80/256 for Dense under the human criteria. The categories describe observed failures in an answer. They support targeted debugging and do not identify the upstream component causally in every case.

### Speaker and reply context

In Technology `user_implicit_27`, User_9 states the coordination list in `Msg_224`. Dense placed a reply from User_7 first and omitted the parent, then gave a broader and partly wrong list. BM25 kept the target user's own statement at rank 1. This case supports protecting lexical anchors while using speaker identity for missing evidence.

### Time, revisions and missing context

Finance `knowledge_update_14` illustrates a revision problem. The earlier SLA message `Msg_2363` remained retrievable while its reply-chain revision `Msg_2649` supplied the queue tolerance and revalidation rule. Finance `temporal_21` illustrates a different problem. The timestamped `Msg_8383` was already at rank 1 and the model still failed to resolve “today” into the requested date. These cases motivate measuring evidence presence separately from downstream correctness.

<!-- page -->

## Scope-and-topic evidence selection

The frozen implementation is `hybrid_scope_budget_topic`. It takes the BM25 top ten as the starting set. The five highest BM25 ranks remain in order. Coverage and candidate eligibility determine whether up to three unprotected positions can be replaced.

**Scope.** The selector matches channel names and the longest named phase in the question. It matches explicit user IDs and the asking user for first-person questions. A message gains 0.24 for group, 0.23 for phase and 0.17 for speaker agreement. The highest attained score defines the candidate scope.

**Topic.** Remove matched phase/group phrases to form a focal query when available. Scope members with positive focal BM25 scores in the top 64 count as topical matches. If this would leave fewer usable additions than metadata-only coverage can fill, the gate falls back to metadata coverage. The target is three covered messages.

**Choice of additions.** For BM25 and Dense ranks B and D, the normalized fusion is [1/(12+B) + 0.65/(12+D)] / (1.65/13). With a focal query, the candidate score is 0.65 times fusion plus 0.35 times focal reciprocal rank, plus scope. Without scope, the method returns the BM25 list. All selected evidence remains in original message format.

{{selection_table}}

The older local-scope policy scored 52/128 on development. The selected version reached 57/128 with six gains and one loss. A reply-update prototype reached 58/128 and was retired before the final selection. The four follow-ups in Table 3 all scored at or below 56/128.

Two related trials explain the development path. Adding a 0.10 group bonus left the paired score at 44/128. An event-query intervention raised verified support coverage from 18 to 21 of 25 time questions and finished at 53/128 overall for relevance-based replacement. The final version was frozen before analysis and formal testing.

{{scope_table}}

Scope matches measure where the selected messages came from. In 17 analysis questions with a previously reviewed speaker or group error, the three methods scored 1, 1 and 3, respectively. A message outside the recognized scope can still be part of a useful cross-channel chain.

<!-- page -->

## Matched evaluation and resource trade-off

All arms use Qwen3-8B BF16, greedy decoding without thinking, seed 42, QA batches of up to 16, ten distinct messages and the same judge prompt. The generation caps are 512 answer tokens and 256 judge tokens. Every result is paired by domain, question type and ID.

{{analysis_table}}

Scope + topic gained 8 correct answers over BM25 on analysis, with 12 gains and 4 losses, and 18 over Dense with 47 gains and 29 losses. Term ambiguity and user-implicit questions account for seven of the eight net gains over BM25.

{{test_table}}

{{test_paired}}

{{posthoc_test}}

{{resource_table}}

On RTX A6000, means include ranking and E5 query encoding where applicable, and exclude model/index setup and QA. Input tokens include the prompt and exclude padding. Peak allocated VRAM is the larger of two independent domain runs per method. Dense and Scope + topic share verified E5 passage caches. Query embeddings and QA are computed per method. The tail policy preserves the message budget and answer input length. Its principal overhead is retrieval time.

<!-- page -->

## Evidence and conclusion

In ten analysis questions with previously verified support IDs, BM25 hit 7, Dense hit 8 and Scope + topic hit 8 at rank ten. A hit means at least one annotated supporting message. The separate 23-question review covers all 16 judgment flips relative to BM25, plus Dense contrasts and other diagnostic cases.

**Recovery.** Technology `multi_hop_29` gains `Msg_5831` at rank 10 and removes a NotificationAgent status message from the same-named phase. The added CodeReviewAgent message asks for a separate platform scope and QA five-state matrix. Both baselines answer with other testing procedures.

**Failure.** Technology `user_implicit_16` still carries `Msg_26706` at rank 7. Its statement that UX was frozen comes from Observability Stack Design. The answer applies it to Pipeline Architecture Design even though changes are still under discussion in the target phase. Finance `user_implicit_2` shows a retrieval hit followed by an answer about a different blocker of the same speaker.

**Judging.** In Finance `abstention_4`, the reference says unavailable while two original messages name Compliance. The official judge penalizes Dense's answer that agrees with the corpus. Two analysis flips relative to BM25 also have identical ordered evidence. These effects remain in the frozen scores and are flagged in the review.

**Formal test.** Finance `user_implicit_7` retains `Msg_18259` at rank 2. The message names a moving control-mapping revision as the blocker. The hybrid answer substitutes cross-team alignment. The other loss, `term_ambiguity_12`, retains several direct approval messages and adds an extra responsibility in the answer.

**Conclusion.** Scope and topic improve accuracy on analysis at additional ranking cost. The formal test finishes two answers behind BM25 and one behind Dense. One test outcome changes accuracy by 2.33 points. Two synthetic domains, incomplete support labels and an earlier quarantined prototype on the same question split limit broader claims.

The repository preserves the original code snapshot, data, configs, raw answers, judgments and selected evidence. The Part 4 replay command displays the evidence change and the original answer for each method without loading a model.

### References

[1] J. Yang et al. GroupMemBench: Benchmarking LLM Agent Memory in Multi-Party Conversations. NeurIPS, 2026. [arXiv:2605.14498](https://arxiv.org/abs/2605.14498).

[2] C. Hu et al. Evaluating Long-Horizon Memory for Multi-Party Collaborative Dialogues. KDD, 2026. [DOI](https://doi.org/10.1145/3770855.3817589).

[3] S. Robertson and H. Zaragoza. The Probabilistic Relevance Framework: BM25 and Beyond. FnT IR, 2009. [DOI](https://doi.org/10.1561/1500000019).

[4] L. Wang et al. Text Embeddings by Weakly-Supervised Contrastive Pre-training. 2022. [arXiv:2212.03533](https://arxiv.org/abs/2212.03533).

[5] G. V. Cormack, C. L. A. Clarke, and S. Buettcher. Reciprocal Rank Fusion Outperforms Condorcet and Individual Rank Learning Methods. SIGIR, 2009. [DOI](https://doi.org/10.1145/1571941.1572114).

[6] A. Yang et al. Qwen3 Technical Report. 2025. [arXiv:2505.09388](https://arxiv.org/abs/2505.09388).

[7] L. Zheng et al. Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena. NeurIPS, 2023. [arXiv:2306.05685](https://arxiv.org/abs/2306.05685).
