| Cohort | Method | Correct | Wrong → correct | Correct → wrong | Evidence changed |
| --- | --- | ---: | ---: | ---: | ---: |
| Stratified | bm25 | 17/36 | 0 | 2 | 5 |
| Stratified | dense | 15/36 | 3 | 7 | 36 |
| Stratified | hybrid_scope_query | 19/36 | 0 | 0 | 0 |
| Stratified | hybrid_scope_budget_topic | 21/36 | 2 | 0 | 4 |
| Stratified | repair_update_scope | 21/36 | 2 | 0 | 4 |
| Diagnostic | bm25 | 2/12 | 0 | 0 | 2 |
| Diagnostic | dense | 0/12 | 0 | 2 | 12 |
| Diagnostic | hybrid_scope_query | 2/12 | 0 | 0 | 0 |
| Diagnostic | hybrid_scope_budget_topic | 2/12 | 0 | 0 | 4 |
| Diagnostic | repair_update_scope | 3/12 | 1 | 0 | 5 |
| Pilot total | bm25 | 19/48 | 0 | 2 | 7 |
| Pilot total | dense | 15/48 | 3 | 9 | 48 |
| Pilot total | hybrid_scope_query | 21/48 | 0 | 0 | 0 |
| Pilot total | hybrid_scope_budget_topic | 23/48 | 2 | 0 | 8 |
| Pilot total | repair_update_scope | 24/48 | 3 | 0 | 9 |
| Outside pilot | bm25 | 29/80 | 0 | 2 | 8 |
| Outside pilot | dense | 25/80 | 7 | 13 | 80 |
| Outside pilot | hybrid_scope_query | 31/80 | 0 | 0 | 0 |
| Outside pilot | hybrid_scope_budget_topic | 34/80 | 4 | 1 | 16 |
| Outside pilot | repair_update_scope | 34/80 | 4 | 1 | 16 |
| Development total | bm25 | 48/128 | 0 | 4 | 15 |
| Development total | dense | 40/128 | 10 | 22 | 128 |
| Development total | hybrid_scope_query | 52/128 | 0 | 0 | 0 |
| Development total | hybrid_scope_budget_topic | 57/128 | 6 | 1 | 24 |
| Development total | repair_update_scope | 58/128 | 7 | 1 | 25 |

| Domain | Question | Method | Support ID and top-10 rank | Verdict |
| --- | --- | --- | --- | --- |
| Finance | knowledge_update_14 | bm25 | — | Incorrect |
| Finance | knowledge_update_14 | dense | — | Incorrect |
| Finance | knowledge_update_14 | hybrid_scope_query | — | Incorrect |
| Finance | knowledge_update_14 | hybrid_scope_budget_topic | — | Incorrect |
| Finance | knowledge_update_14 | repair_update_scope | Msg_2649 #1 | Correct |
| Technology | term_ambiguity_19 | bm25 | — | Incorrect |
| Technology | term_ambiguity_19 | dense | — | Incorrect |
| Technology | term_ambiguity_19 | hybrid_scope_query | — | Incorrect |
| Technology | term_ambiguity_19 | hybrid_scope_budget_topic | — | Incorrect |
| Technology | term_ambiguity_19 | repair_update_scope | — | Incorrect |
| Technology | user_implicit_26 | bm25 | Msg_9070 #1 | Incorrect |
| Technology | user_implicit_26 | dense | — | Incorrect |
| Technology | user_implicit_26 | hybrid_scope_query | Msg_9070 #1 | Incorrect |
| Technology | user_implicit_26 | hybrid_scope_budget_topic | Msg_9070 #1 | Incorrect |
| Technology | user_implicit_26 | repair_update_scope | Msg_9070 #1 | Incorrect |
| Technology | user_implicit_8 | bm25 | — | Incorrect |
| Technology | user_implicit_8 | dense | — | Incorrect |
| Technology | user_implicit_8 | hybrid_scope_query | Msg_5288 #10 | Incorrect |
| Technology | user_implicit_8 | hybrid_scope_budget_topic | Msg_5288 #9 | Correct |
| Technology | user_implicit_8 | repair_update_scope | Msg_5288 #9 | Correct |
