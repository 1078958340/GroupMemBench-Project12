# Analysis metadata audit

The group and speaker cohorts contain questions whose frozen parser recognizes one group or one speaker, respectively. For a first-person question, the recognized speaker can come from the asking-user ID. Matches measure metadata alignment. A message outside that scope can still be useful evidence.

| Cohort | Questions | Metric | BM25 | Dense | 57 version |
| --- | ---: | --- | ---: | ---: | ---: |
| One recognized group | 7 | Matching slots | 34/70 | 49/70 | 41/70 |
| One recognized group | 7 | Questions with a match | 5/7 | 6/7 | 7/7 |
| One recognized speaker | 27 | Matching slots | 103/270 | 88/270 | 125/270 |
| One recognized speaker | 27 | Questions with a match | 27/27 | 26/27 | 27/27 |

Part 2 had 17 distinct analysis questions with a speaker, group or scope error on at least one archived baseline. On this fixed diagnostic subset, the new runs answered 1/17 (BM25), 1/17 (Dense), 3/17 (57 version). The current counts are frozen judge outcomes for those questions.
