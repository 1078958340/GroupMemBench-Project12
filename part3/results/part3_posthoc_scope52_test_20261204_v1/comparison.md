# Post-hoc comparison of the previously developed 52 version

The 52/128 variant was evaluated after the frozen formal results were known. The formal comparison continues to identify Scope + topic as the preselected method.

| Question type | BM25 | Dense | Frozen 57 | Archived 52 |
| --- | ---: | ---: | ---: | ---: |
| abstention | 4/6 (66.67%) | 4/6 (66.67%) | 4/6 (66.67%) | 4/6 (66.67%) |
| knowledge_update | 1/7 (14.29%) | 1/7 (14.29%) | 1/7 (14.29%) | 1/7 (14.29%) |
| multi_hop | 4/9 (44.44%) | 3/9 (33.33%) | 4/9 (44.44%) | 4/9 (44.44%) |
| temporal | 1/8 (12.50%) | 1/8 (12.50%) | 1/8 (12.50%) | 1/8 (12.50%) |
| term_ambiguity | 2/8 (25.00%) | 1/8 (12.50%) | 1/8 (12.50%) | 1/8 (12.50%) |
| user_implicit | 1/5 (20.00%) | 2/5 (40.00%) | 0/5 (0.00%) | 1/5 (20.00%) |
| overall | 13/43 (30.23%) | 12/43 (27.91%) | 11/43 (25.58%) | 12/43 (27.91%) |

| Archived 52 vs. | Wrong to correct | Correct to wrong |
| --- | ---: | ---: |
| BM25 | 0 | 1 |
| Dense | 4 | 4 |
| Frozen 57 | 1 | 0 |
