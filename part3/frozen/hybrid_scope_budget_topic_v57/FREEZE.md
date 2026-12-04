# Part 3 最终方法冻结记录

2026-12-03 冻结 `hybrid_scope_budget_topic` 为最终方法。选择依据为开发集 57/128，原运行 `part3_scope_combination_dev_20261203_v1`。本轮分析集 256 题用于验证已选方法。43 道正式测试题待确认。

## 代码和配置

- [source](source/) 保存原开发运行的源文件与问答模板。逐个核对了开发运行记录中的 12 个 Python 源码摘要。冻结的 `hybrid.py` 来自当时的开发运行，SHA-256 为 `e475e108bfb788c4447364b6a1a9ed719b6824104c55365e991ad6289d9e4b01`。
- [retrieval.json](retrieval.json) 保存开发运行的检索配置。[protocol.json](protocol.json) 保存方法内的固定策略、数据与模型摘要、生成与评分规则。 [SHA256SUMS](SHA256SUMS) 校验本目录的冻结文件。
- 以 BM25 前十为起点，识别题面的发言人、群组与阶段，测算作用域及正文主题的覆盖。用正文 BM25 前 64 且得分为正的主题消息筛选候选，候选不足时按原作用域覆盖规则回退。保留 BM25 前五条，最多补进三条消息。存在局部查询词时，相关性取 BM25/E5 名次融合的 0.65、局部 BM25 名次的 0.35，再加作用域分。三组都送入沿官方格式呈现的十条原始消息。

## 问答、评分和资源统计

| 项目 | 固定口径 |
| --- | --- |
| 评测 | Finance 和 Technology 各 128 道冻结分析题。BM25、E5 Dense 和最终方法按题配对。 |
| 生成 | 同一个 Qwen3-8B 检查点，BF16，禁用思考和采样，种子 42。回答和判分的最大新增 token 数分别为 512 和 256，批量 16。 |
| 评分 | 沿用官方回答与裁判模板，独立调用同一模型判分。按官方 `parse_judgment` 判为 `True` 的题数除以该组全部题数，未解析判分保留在分母。总体和六个题型按两领域题数微平均。人工复核单列。 |
| 检索耗时 | 每题检索阶段的墙钟时间，计算排序以及适用的 E5 查询编码时间。排除模型、索引、语料向量准备和问答时间。 |
| 输入 token | 用 Qwen tokenizer 对完整模板计数，取注意力掩码之和，排除 batch padding。回答和裁判分别汇总。 |
| 峰值显存 | 每种方法、每个领域各用一个新进程。记录从模型与索引准备到全部问答结束的 PyTorch 峰值已分配显存。方法汇总取两领域较大值。 |
| 复用 | 校验合格的 E5 语料向量可以复用。方法之间独立编码查询、回答和判分，历史问答回放关闭。日志和逐题测量记录实际缓存使用。 |

## 复跑分析集

从服务器项目根目录用 Bash 运行，需要项目内的冻结分析题、语料和协议中记录的模型。脚本从此处的源文件启动，按方法独立输出。原目录缺少某个方法的完整结果时，可以用同一 run-id 补跑该方法。

```bash
cd /home/user/projects/GroupMemBench-main
run_id=part3_final57_analysis_repro_$(date +%Y%m%d_%H%M%S)
bash part3/frozen/hybrid_scope_budget_topic_v57/run_analysis.sh "$run_id"
/home/user/nlp12/bin/python -B -m part3.summarize_final_analysis "results/nlp12/$run_id"
```
