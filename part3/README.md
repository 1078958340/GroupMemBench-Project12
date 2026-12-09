# Part 3 · 作用域与主题补证

最终方法 **hybrid_scope_budget_topic（57 版）** 从 BM25 的十条开始，保护前五条。题面识别出人、群或阶段时，筛选正文主题匹配的同作用域候选，最多补进三条。三组统一用 Qwen3-8B 回答和评分，每题输入十条原始消息。方法依据 128 道开发题定型，分析和正式测试选用互斥题目。

## 读结果

| 资料 | 内容 |
| --- | --- |
| [冻结记录](frozen/hybrid_scope_budget_topic_v57/FREEZE.md) | 原始代码快照、检索配置、模型与数据摘要、评分及资源口径 |
| [开发集主线](results/part3_scope_combination_dev_20261203_v1/cohorts.md) | BM25 48/128、Dense 40/128、52 版 52/128、57 版 57/128 |
| [256 题分析比较](results/part3_final57_analysis_20261203_v1/comparison.md) | BM25 82/256、Dense 72/256、57 版 90/256，含六类准确率和资源测量 |
| [分析集原文复核](results/part3_final57_analysis_20261203_v1/manual_review.md) | 23 个案例，覆盖 57 版相对 BM25 的 16 道判分翻转 |
| [人物和群组对齐](results/part3_final57_analysis_20261203_v1/metadata_audit.md) | 已识别单一作用域的证据槽位与历史错群错人子集 |
| [43 题正式测试](results/part3_final57_test_20261204_v1/comparison.md) | BM25 13/43、Dense 12/43、57 版 11/43，含六类准确率和资源测量 |
| [正式测试原文复核](results/part3_final57_test_20261204_v1/manual_review.md) | 两道相对 BM25 的对转错及 Dense 有效补证案例 |
| [52 版事后对照](results/part3_posthoc_scope52_test_20261204_v1/comparison.md) | 已有的局部查询版本复跑 43 题，结果 12/43。 [代表案例](results/part3_posthoc_scope52_test_20261204_v1/manual_review.md) |

所有正式运行的 **arms/** 按方法、领域、题型分存逐题证据、模型答案、裁判答案和 token 计数。**logs/** 保留原运行日志，运行根目录保留协议和源码校验清单。复跑入口见 [环境与运行说明](../docs/REPRODUCIBILITY.md)。

冻结记录保留了 2026-12-03 当时的状态。正式测试于 2026-12-04 完成，以本页链接的结果归档为准。

## 开发路线

[实验档案](EXPERIMENTS.md) 保留试验决策、独立对照、逐题文件和命令。阅读顺序可从早期的回复图与局部查询，接到主题筛选和预算，再看主线相关的三个诊断：

- [群组加分](results/part3_group_ablation_dev_20261203_v1/comparison.md) 单独检验 0.10 的群组分。
- [事项补证](results/part3_event_evidence_dev_20261203_v1/comparison.md) 比较额外候选、相关性替换和互补性替换。
- [四项独立消融](results/part3_scope_ablation_dev_20261203_v1/comparison.md) 区分起点、作用域优先、关系加权与事实去重。

本部分使用分析集和正式测试来比较已经定型的方法。模型判分与原文复核单列保存。
