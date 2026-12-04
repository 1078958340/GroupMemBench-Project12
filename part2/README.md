# Part 2 错误分析

- [终审分析](Part2_Final_Error_Analysis.md) 包含评分标准、七类错误分布及带消息 ID 的案例。
- [逐条复核](Part2_Final_Reviewed_Answers.csv) 保存 Part 1 的全部 768 份回答的 0/1 评分、错误标签和证据。按 `split`、`domain`、`benchmark_question_type`、`question_id`、`method` 关联 [Part 1 原始结果](../part1/results/)。

| 划分 | BM25 | Dense |
| --- | ---: | ---: |
| 开发集 | 49/128 | 43/128 |
| 分析集 | 88/256 | 80/256 |

单评审终审共判对 260 条、判错 508 条。其中 38 条归于人物、群组或作用域错配。整理时逐条核对了题目、提问者、参考答案、原始回答和前十消息的顺序。

`decision` 保存主错误标签或正确标签 `C`。`case_evidence_message_ids` 是重点案例的原文索引。`adjudicated_reference_answer` 记录复核中有证据支持的参考答案修订。基准原答案保存在 `reference_answer`。
