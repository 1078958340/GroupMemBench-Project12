# Frozen Part 3 test comparison

Verified 43 paired test questions and 129 QA inputs.
Each input comprises ten unique, original formatted messages.

| Question type | BM25 | Dense | 57 version |
| --- | ---: | ---: | ---: |
| abstention | 4/6 (66.67%) | 4/6 (66.67%) | 4/6 (66.67%) |
| knowledge_update | 1/7 (14.29%) | 1/7 (14.29%) | 1/7 (14.29%) |
| multi_hop | 4/9 (44.44%) | 3/9 (33.33%) | 4/9 (44.44%) |
| temporal | 1/8 (12.50%) | 1/8 (12.50%) | 1/8 (12.50%) |
| term_ambiguity | 2/8 (25.00%) | 1/8 (12.50%) | 1/8 (12.50%) |
| user_implicit | 1/5 (20.00%) | 2/5 (40.00%) | 0/5 (0.00%) |
| overall | 13/43 (30.23%) | 12/43 (27.91%) | 11/43 (25.58%) |

## Paired changes

| 57 version vs. | Wrong → correct | Correct → wrong | Evidence set changed | Order only | Same ordered evidence with a changed verdict |
| --- | ---: | ---: | ---: | ---: | ---: |
| BM25 | 0 | 2 | 9 | 0 | 0 |
| Dense | 4 | 5 | 43 | 0 | 0 |

[Every changed verdict](paired_flips.md)
[Manual review of representative cases](manual_review.md)

## Resource measurements

Device for all runs: NVIDIA RTX A6000.

Retrieval includes per-question ranking and E5 query encoding, where applicable. Input token means exclude padding. Peak VRAM is PyTorch allocated memory, taking the larger individual domain run.

| Method | Mean retrieval ms | Mean ranking and preparation ms | Mean query encoding ms | Mean answer input tokens | Mean judge input tokens | Peak allocated GiB | Reused answers / judgments | Unclear judgments |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BM25 | 322.655 | 322.655 | 0.000 | 1842.70 | 177.33 | 23.457 | 0 / 0 | 0 |
| Dense | 31.046 | 7.385 | 23.661 | 1867.63 | 169.86 | 24.021 | 0 / 0 | 0 |
| 57 version | 423.288 | 401.064 | 22.224 | 1839.79 | 174.12 | 23.866 | 0 / 0 | 0 |

| Domain | Method | Peak allocated bytes | E5 passage cache | Setup seconds |
| --- | --- | ---: | --- | ---: |
| Finance | BM25 | 25187081728 | — | 9.661 |
| Finance | Dense | 25792443904 | `de1fc5fda60cecba8862` (verified reuse) | 9.439 |
| Finance | 57 version | 25626151424 | `de1fc5fda60cecba8862` (verified reuse) | 11.811 |
| Technology | BM25 | 24885363712 | — | 9.832 |
| Technology | Dense | 25424427520 | `f7ce9eeaa977feba2dc6` (verified reuse) | 9.656 |
| Technology | 57 version | 25324433408 | `f7ce9eeaa977feba2dc6` (verified reuse) | 8.441 |
