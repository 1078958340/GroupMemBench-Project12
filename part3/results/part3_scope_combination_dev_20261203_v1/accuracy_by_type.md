| Question type | bm25 | dense | hybrid_scope_query | hybrid_scope_budget_topic | repair_update_scope |
| --- | ---: | ---: | ---: | ---: | ---: |
| abstention | 14/17 (82.35%) | 11/17 (64.71%) | 14/17 (82.35%) | 14/17 (82.35%) | 14/17 (82.35%) |
| knowledge_update | 9/21 (42.86%) | 7/21 (33.33%) | 10/21 (47.62%) | 11/21 (52.38%) | 12/21 (57.14%) |
| multi_hop | 8/26 (30.77%) | 9/26 (34.62%) | 9/26 (34.62%) | 10/26 (38.46%) | 10/26 (38.46%) |
| temporal | 6/25 (24.00%) | 5/25 (20.00%) | 6/25 (24.00%) | 6/25 (24.00%) | 6/25 (24.00%) |
| term_ambiguity | 6/27 (22.22%) | 4/27 (14.81%) | 6/27 (22.22%) | 8/27 (29.63%) | 8/27 (29.63%) |
| user_implicit | 5/12 (41.67%) | 4/12 (33.33%) | 7/12 (58.33%) | 8/12 (66.67%) | 8/12 (66.67%) |
| overall | 48/128 (37.50%) | 40/128 (31.25%) | 52/128 (40.62%) | 57/128 (44.53%) | 58/128 (45.31%) |

Paired comparison against bm25
dense: 12 wrong → correct, 20 correct → wrong
hybrid_scope_query: 4 wrong → correct, 0 correct → wrong
hybrid_scope_budget_topic: 9 wrong → correct, 0 correct → wrong
repair_update_scope: 10 wrong → correct, 0 correct → wrong
