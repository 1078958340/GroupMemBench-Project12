Verified all 128 paired questions and 640 raw-message QA inputs against the frozen development protocol.

| Question type | 57 version | 57 tail | Scope first | Direct relation | Fact dedup |
| --- | ---: | ---: | ---: | ---: | ---: |
| abstention | 14/17 (82.35%) | 13/17 (76.47%) | 14/17 (82.35%) | 14/17 (82.35%) | 14/17 (82.35%) |
| knowledge_update | 11/21 (52.38%) | 9/21 (42.86%) | 10/21 (47.62%) | 11/21 (52.38%) | 11/21 (52.38%) |
| multi_hop | 10/26 (38.46%) | 8/26 (30.77%) | 9/26 (34.62%) | 10/26 (38.46%) | 9/26 (34.62%) |
| temporal | 6/25 (24.00%) | 6/25 (24.00%) | 6/25 (24.00%) | 6/25 (24.00%) | 6/25 (24.00%) |
| term_ambiguity | 8/27 (29.63%) | 6/27 (22.22%) | 6/27 (22.22%) | 8/27 (29.63%) | 7/27 (25.93%) |
| user_implicit | 8/12 (66.67%) | 10/12 (83.33%) | 8/12 (66.67%) | 7/12 (58.33%) | 9/12 (75.00%) |
| overall | 57/128 (44.53%) | 52/128 (40.62%) | 53/128 (41.41%) | 56/128 (43.75%) | 56/128 (43.75%) |

| Method | Evidence set changed | Order only | Wrong → correct | Correct → wrong | Reviewed questions hit | Support messages hit | Gained hits | Lost hits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 57 version | 0 | 0 | 0 | 0 | 27/38 | 51 | 0 | 0 |
| 57 tail | 126 | 0 | 10 | 15 | 27/38 | 50 | 1 | 1 |
| Scope first | 28 | 1 | 1 | 5 | 25/38 | 49 | 0 | 2 |
| Direct relation | 1 | 1 | 0 | 1 | 27/38 | 51 | 0 | 0 |
| Fact dedup | 7 | 3 | 1 | 2 | 27/38 | 51 | 0 | 0 |

| Reviewed question | 57 version | 57 tail | Scope first | Direct relation | Fact dedup |
| --- | --- | --- | --- | --- | --- |
| Finance knowledge_update_14 | — | — | — | — | — |
| Finance multi_hop_26 | Msg_18023 #8, Msg_1232 #9 | Msg_18023 #8, Msg_1232 #9 | Msg_18023 #10 | Msg_18023 #8, Msg_1232 #9 | Msg_18023 #8, Msg_1232 #10 |
| Finance multi_hop_38 | Msg_7053 #7 | Msg_28087 #6, Msg_18765 #7, Msg_29758 #10 | Msg_7053 #7, Msg_18765 #10 | Msg_7053 #7 | Msg_7053 #7 |
| Finance temporal_5 | Msg_2490 #1, Msg_2632 #3 | Msg_2490 #1, Msg_2632 #3, Msg_3062 #9 | Msg_2490 #1, Msg_2632 #3 | Msg_2490 #1, Msg_2632 #3 | Msg_2490 #1, Msg_2632 #3 |
| Finance temporal_45 | — | — | — | — | — |
| Finance temporal_16 | Msg_16511 #1 | Msg_16511 #1 | Msg_16511 #1 | Msg_16511 #1 | Msg_16511 #1 |
| Finance temporal_38 | Msg_1945 #1 | Msg_1945 #1 | Msg_1945 #1 | Msg_1945 #1 | Msg_1945 #1 |
| Finance temporal_36 | — | — | — | — | — |
| Finance temporal_17 | Msg_24256 #3, Msg_25347 #4 | Msg_24256 #3, Msg_25347 #4 | Msg_24256 #3, Msg_25347 #4 | Msg_24256 #3, Msg_25347 #4 | Msg_24256 #3, Msg_25347 #4 |
| Finance temporal_34 | Msg_18926 #2 | Msg_18926 #2 | Msg_18926 #2 | Msg_18926 #2 | Msg_18926 #2 |
| Finance temporal_43 | — | — | — | — | — |
| Finance temporal_30 | — | — | — | — | — |
| Finance temporal_2 | Msg_29415 #1 | Msg_29415 #1 | Msg_29415 #1 | Msg_29415 #1 | Msg_29415 #1 |
| Finance temporal_20 | Msg_2150 #1 | Msg_2150 #1 | Msg_2150 #1 | Msg_2150 #1 | Msg_2150 #1 |
| Finance temporal_22 | Msg_28171 #4 | Msg_28171 #4 | Msg_28171 #4 | Msg_28171 #4 | Msg_28171 #4 |
| Finance temporal_37 | — | — | — | — | — |
| Finance temporal_7 | Msg_11264 #1 | Msg_11264 #1 | Msg_11264 #1 | Msg_11264 #1 | Msg_11264 #1 |
| Finance user_implicit_9 | Msg_2380 #10 | Msg_2380 #10 | Msg_2380 #9 | Msg_2380 #10 | Msg_2380 #10 |
| Technology knowledge_update_34 | — | — | — | — | — |
| Technology knowledge_update_18 | — | — | — | — | — |
| Technology knowledge_update_20 | Msg_3973 #9 | — | — | Msg_3973 #9 | Msg_3973 #9 |
| Technology temporal_10 | — | Msg_3428 #10 | — | — | — |
| Technology temporal_37 | Msg_11758 #1, Msg_12529 #4, Msg_12001 #6, Msg_11668 #7, Msg_11790 #9, Msg_11918 #10 | Msg_11758 #1, Msg_12529 #4, Msg_12001 #6, Msg_11668 #7, Msg_12382 #10 | Msg_11758 #1, Msg_12529 #4, Msg_12001 #6, Msg_11668 #7, Msg_11790 #9, Msg_11918 #10 | Msg_11758 #1, Msg_12529 #4, Msg_12001 #6, Msg_11668 #7, Msg_11790 #9, Msg_11918 #10 | Msg_11758 #1, Msg_12529 #4, Msg_12001 #6, Msg_11668 #7, Msg_11790 #9, Msg_11918 #10 |
| Technology temporal_6 | Msg_25668 #1, Msg_25752 #9 | Msg_25668 #1, Msg_25752 #9 | Msg_25668 #1, Msg_25752 #9 | Msg_25668 #1, Msg_25752 #9 | Msg_25668 #1, Msg_25752 #9 |
| Technology temporal_16 | Msg_19501 #1, Msg_20487 #2, Msg_20685 #3, Msg_20505 #4, Msg_20319 #7, Msg_25654 #8, Msg_26384 #9, Msg_27840 #10 | Msg_19501 #1, Msg_20487 #2, Msg_20685 #3, Msg_20505 #4, Msg_17900 #7, Msg_16539 #9, Msg_27840 #10 | Msg_19501 #1, Msg_20487 #2, Msg_20685 #3, Msg_20505 #4, Msg_20319 #7, Msg_25654 #8, Msg_26384 #9, Msg_27840 #10 | Msg_19501 #1, Msg_20487 #2, Msg_20685 #3, Msg_20505 #4, Msg_20319 #7, Msg_25654 #8, Msg_26384 #9, Msg_27840 #10 | Msg_19501 #1, Msg_20487 #2, Msg_20685 #3, Msg_20505 #4, Msg_20319 #7, Msg_25654 #8, Msg_26384 #9, Msg_27840 #10 |
| Technology temporal_23 | Msg_21490 #4, Msg_21016 #5, Msg_21365 #8 | Msg_21490 #4, Msg_21016 #5 | Msg_21490 #4, Msg_21016 #5, Msg_21365 #8 | Msg_21490 #4, Msg_21016 #5, Msg_21365 #8 | Msg_21490 #4, Msg_21016 #5, Msg_21365 #8 |
| Technology temporal_15 | — | — | — | — | — |
| Technology temporal_27 | Msg_11883 #1 | Msg_11883 #1 | Msg_11883 #1 | Msg_11883 #1 | Msg_11883 #1 |
| Technology temporal_1 | Msg_26195 #2 | Msg_26195 #2 | Msg_26195 #2 | Msg_26195 #2 | Msg_26195 #2 |
| Technology temporal_13 | Msg_10106 #6, Msg_8198 #10 | Msg_10106 #6 | Msg_10106 #6, Msg_8198 #10 | Msg_10106 #6, Msg_8198 #10 | Msg_10106 #6, Msg_8198 #10 |
| Technology temporal_34 | Msg_7852 #1, Msg_7860 #2 | Msg_7852 #1, Msg_7860 #2 | Msg_7852 #1, Msg_7860 #2 | Msg_7852 #1, Msg_7860 #2 | Msg_7852 #1, Msg_7860 #2 |
| Technology temporal_30 | Msg_4061 #4, Msg_5910 #5, Msg_5400 #7, Msg_5935 #8, Msg_3845 #10 | Msg_4061 #4, Msg_5910 #5, Msg_5400 #7, Msg_5935 #8, Msg_4770 #10 | Msg_4061 #4, Msg_5910 #5, Msg_5400 #7, Msg_5935 #8, Msg_3845 #10 | Msg_4061 #4, Msg_5910 #5, Msg_5400 #7, Msg_5935 #8, Msg_3845 #10 | Msg_4061 #4, Msg_5910 #5, Msg_5400 #7, Msg_5935 #8, Msg_3845 #10 |
| Technology term_ambiguity_19 | — | — | — | — | — |
| Technology term_ambiguity_11 | Msg_5097 #9 | Msg_5097 #9 | — | Msg_5097 #9 | Msg_5097 #9 |
| Technology user_implicit_26 | Msg_9070 #1 | Msg_9070 #1 | Msg_9070 #1 | Msg_9070 #1 | Msg_9070 #1 |
| Technology user_implicit_23 | Msg_1930 #8 | Msg_1930 #8 | Msg_1930 #9 | Msg_1930 #8 | Msg_1930 #8 |
| Technology user_implicit_8 | Msg_5288 #9 | Msg_5288 #9 | Msg_5288 #9 | Msg_5288 #8 | Msg_5288 #8 |
| Technology user_implicit_22 | Msg_19811 #9 | Msg_19811 #9 | Msg_19811 #10 | Msg_19811 #9 | Msg_19811 #9 |
