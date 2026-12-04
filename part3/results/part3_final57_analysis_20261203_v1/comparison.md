# Frozen Part 3 analysis comparison

Verified 256 paired analysis questions and 768 QA inputs.
Each input comprises ten unique, original formatted messages.

| Question type | BM25 | Dense | 57 version |
| --- | ---: | ---: | ---: |
| abstention | 23/34 (67.65%) | 17/34 (50.00%) | 24/34 (70.59%) |
| knowledge_update | 11/40 (27.50%) | 10/40 (25.00%) | 11/40 (27.50%) |
| multi_hop | 19/54 (35.19%) | 21/54 (38.89%) | 19/54 (35.19%) |
| temporal | 15/49 (30.61%) | 6/49 (12.24%) | 15/49 (30.61%) |
| term_ambiguity | 3/53 (5.66%) | 8/53 (15.09%) | 7/53 (13.21%) |
| user_implicit | 11/26 (42.31%) | 10/26 (38.46%) | 14/26 (53.85%) |
| overall | 82/256 (32.03%) | 72/256 (28.12%) | 90/256 (35.16%) |

## Paired changes

| 57 version vs. | Wrong → correct | Correct → wrong | Evidence set changed | Order only | Same ordered evidence with a changed verdict |
| --- | ---: | ---: | ---: | ---: | ---: |
| BM25 | 12 | 4 | 62 | 0 | 2 |
| Dense | 47 | 29 | 256 | 0 | 0 |

[Every changed verdict](paired_flips.md)
[Manual review of representative cases](manual_review.md)

## Previously documented support cases

Ten answerable cases from the Part 2 review and the Part 3 handoff. Support was rechecked against the raw corpus before comparing the new analysis results.

A hit means at least one verified support message is in the top ten.
The table covers this ten-question diagnostic sample.

| Domain / question | BM25 | Dense | 57 version |
| --- | --- | --- | --- |
| Finance `knowledge_update_23` | — | Msg_4174 #7 | — |
| Finance `temporal_21` | Msg_8383 #1 | Msg_8383 #1 | Msg_8383 #1 |
| Finance `term_ambiguity_30` | Msg_29055 #5, Msg_27578 #7, Msg_29431 #10 | Msg_27578 #4, Msg_29055 #7 | Msg_29055 #5, Msg_27578 #7, Msg_29431 #10 |
| Finance `user_implicit_14` | Msg_13505 #1 | Msg_13505 #10 | Msg_13505 #1 |
| Technology `multi_hop_9` | Msg_3358 #1, Msg_3378 #6 | Msg_3378 #3 | Msg_3358 #1, Msg_3378 #6 |
| Technology `term_ambiguity_16` | Msg_11347 #1, Msg_27441 #9 | — | Msg_11347 #1, Msg_27441 #9 |
| Technology `term_ambiguity_25` | — | Msg_2710 #5 | Msg_2710 #9 |
| Technology `user_implicit_27` | Msg_224 #1 | — | Msg_224 #1 |
| Technology `user_implicit_17` | — | Msg_1158 #4 | — |
| Technology `user_implicit_24` | Msg_5948 #1 | Msg_5948 #10 | Msg_5948 #1 |
| **Questions hit** | 7/10 | 8/10 | 8/10 |

## Resource measurements

Device for all runs: NVIDIA RTX A6000.

Retrieval includes per-question ranking and E5 query encoding, where applicable. Input token means exclude padding. Peak VRAM is PyTorch allocated memory, taking the larger individual domain run.

| Method | Mean retrieval ms | Mean ranking and preparation ms | Mean query encoding ms | Mean answer input tokens | Mean judge input tokens | Peak allocated GiB | Reused answers / judgments | Unclear judgments |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BM25 | 324.179 | 324.179 | 0.000 | 1873.44 | 163.96 | 24.184 | 0 / 0 | 0 |
| Dense | 20.959 | 7.357 | 13.602 | 1889.26 | 178.19 | 24.489 | 0 / 0 | 0 |
| 57 version | 431.617 | 418.593 | 13.024 | 1870.01 | 163.75 | 24.593 | 0 / 0 | 0 |

| Domain | Method | Peak allocated bytes | E5 passage cache | Setup seconds |
| --- | --- | ---: | --- | ---: |
| Finance | BM25 | 25967388672 | — | 9.865 |
| Finance | Dense | 26294915072 | `de1fc5fda60cecba8862` (verified reuse) | 9.181 |
| Finance | 57 version | 26406458368 | `de1fc5fda60cecba8862` (verified reuse) | 12.557 |
| Technology | BM25 | 25088262656 | — | 9.625 |
| Technology | Dense | 25614272512 | `f7ce9eeaa977feba2dc6` (verified reuse) | 9.522 |
| Technology | 57 version | 25541718016 | `f7ce9eeaa977feba2dc6` (verified reuse) | 9.757 |
