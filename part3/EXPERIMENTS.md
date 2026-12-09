# Part 3 群聊证据集合选择

在相同的十条消息预算内，使用发言人、群组、阶段和正文主题补齐检索遗漏的证据。动机与基线失误见 [Part 2 终审](../part2/Part2_Final_Error_Analysis.md)。

正式结果、冻结版本和运行入口见 [Part 3 导航](README.md)。

## 最终方法与冻结分析对照

最终方法为 `hybrid_scope_budget_topic`，开发集 57/128。冻结目录保存当时的代码、检索配置、问答模板、模型和数据摘要，以及统一评分口径。分析集的三个方法各用独立进程在同一 GPU 上评测。 [57 版冻结记录与分析复跑命令](frozen/hybrid_scope_budget_topic_v57/FREEZE.md)

256 道分析题上，BM25、Dense 和 57 版分别为 82/256（32.03%）、72/256（28.12%）和 90/256（35.16%）。57 版相对 BM25 净增八题，其中术语歧义四题、隐含用户指代三题、拒答一题。全部 768 份问答输入均核对为十条独立的原始消息。 [六类准确率、逐题变化及资源统计](results/part3_final57_analysis_20261203_v1/comparison.md)

十道前序已核实支持消息的分析题上，三组的前十命中数分别为 7、8 和 8。原文复核覆盖相对 BM25 的全部 16 道判分翻转，以及若干 Dense 对照。Technology `multi_hop_29` 的 57 版用 `Msg_5831` 补齐了平台范围与 QA 五态矩阵两个要点。Finance `user_implicit_2` 的 57 版检到目标用户的 `Msg_29592`，答复仍选用了该用户在另一条消息中提到的配置阻塞。 [23 道分析题原文复核](results/part3_final57_analysis_20261203_v1/manual_review.md)

Dense 和 57 版复用了已核验的 E5 语料向量。每组各自检索、回答和判分。43 道 [正式测试](results/part3_final57_test_20261204_v1/comparison.md) 已独立归档。

## 57 版四项独立消融

以 `hybrid_scope_budget_topic` 的 57/128 为对照。四组独立运行，每题使用 10 条标准格式的原始群聊消息，沿用 E5-base-v2、Qwen3-8B、问答和判分模板以及批量大小 16。

| 改动 | 实现 |
| --- | --- |
| 从 57 版开始替换 `hybrid_scope_tail57` | 以 57 版已选十条为起点。候选为原 BM25 前 32、E5 前 32 与该十条的合集，沿用 57 版的融合分、作用域分和适用的局部 BM25 权重。固定前五条，每次在尾部换入能使相关性分数净增最多的候选，最多三次。 |
| 作用域优先 `hybrid_scope_first` | 题面有人、群或阶段约束时，在达到最高作用域分的消息中重新计算正文主题的名次，用该名次沿用前 64 条的筛选范围、覆盖目标、回退与 0.35 局部权重。 |
| 直接关系加权 `hybrid_scope_relation` | 使用 57 版的触发条件、候选池和替换位置。在同一消息陈述里找到所问事项和所需的日期、责任人或条件时，按词项重合度给候选最多 0.25 的加分。 |
| 同事实去重 `hybrid_scope_deduplicate` | 使用 57 版的触发条件、候选池和替换位置。每次选入时，比较已保留消息的群、阶段和 E5 相似度。同群同阶段、相似度超过原配置的 0.88，且候选缺少实质性的新日期、责任人或条件时，按原配置最多扣 0.18。 |

Finance 与 Technology 各六题的检索检查通过。对照的十条证据与归档 57 版逐题相同。四组改变消息集合／仅改变顺序的题数依次为 12／0、7／0、0／1、2／1。 [检索检查](results/part3_scope_ablation_smoke_20261203_v1/checks.md)

证据命中使用 38 道已核实支持消息的开发题。样本包含 25 道时间题，以及 Part 2 和此前的非时间诊断案例，按至少一条支持消息进前十计命中。 [时间题标注](configs/event_temporal_support.json) · [非时间补充标注](configs/scope_ablation_support.json)

| 方法 | 128 题答对 | 错转对／对转错 | 前十命中题 | 新增／丢失命中题 | 支持消息进前十 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 57 版 | 57（44.53%） | — | 27/38 | — | 51 |
| 从 57 版开始替换 | 52（40.62%） | 10／15 | 27/38 | 1／1 | 50 |
| 作用域优先 | 53（41.41%） | 1／5 | 25/38 | 0／2 | 49 |
| 直接关系加权 | 56（43.75%） | 0／1 | 27/38 | 0／0 | 51 |
| 同事实去重 | 56（43.75%） | 1／2 | 27/38 | 0／0 | 51 |

四组分别改变了 126、28、1、7 道题的消息集合，另有 0、1、1、3 道只改变顺序。对照的逐题证据、回答和判分与历史 57 版完全一致，640 个问答输入均核对为十条原始消息。开发集继续保留 57 版。 [六类准确率与逐题证据名次](results/part3_scope_ablation_dev_20261203_v1/comparison.md)

- Technology `temporal_10` 的尾部替换在第 10 位补进 `Msg_3428`。7 月 21 日的原消息说周五锁定入队阈值，回答从 7 月 18 日改为正确的 7 月 25 日。
- Technology `knowledge_update_20` 的尾部替换与作用域优先都换出了第 9 位明确说明新冲突政策的 `Msg_3973`，换入仍在请求决定的 `Msg_3448`，回答由对转错。作用域优先还在 `term_ambiguity_11` 换掉了明确说 branch/rebase 由 repo-integrations 负责的 `Msg_5097`，换入了同阶段的进度消息。
- Technology `user_implicit_8` 的直接关系加权将列出解除阻塞条件的 `Msg_5288` 从第 9 位提至第 8 位。十条消息的集合相同，回答从正确列出条件变成未给出时长。
- Technology `user_implicit_23` 的同事实去重将谈契约稳定性的 `Msg_25243` 换成 `Msg_24294`，第 8 位写明重试约束的 `Msg_1930` 保留。三条消息来自同一人、群和阶段。回答从契约稳定性改为至少一次投递的重试约束，由错转对。
- Finance `term_ambiguity_29` 的判分对日期表述敏感。57 版写成 “by the end of the day on July 8”，同事实去重组写成 “EOD July 8”。两者省略年份，固定裁判给出不同判分。

### 复跑四项消融

在原服务器运行，使用新的 run-id。已有问答只有通过指纹与逐字提示词核对后才复用，缺少历史运行时省去对应的复用参数。

```bash
set -e
cd /home/user/projects/GroupMemBench-main
py=/home/user/nlp12/bin/python
methods=(hybrid_scope_budget_topic hybrid_scope_tail57 hybrid_scope_first hybrid_scope_relation hybrid_scope_deduplicate)
tag=$(date +%Y%m%d_%H%M%S)
smoke_id=part3_scope_ablation_smoke_repro_$tag
for domain in Finance Technology; do
  if [[ "$domain" == Finance ]]; then
    ids=(temporal_37 temporal_36 user_implicit_9 term_ambiguity_9 multi_hop_26 knowledge_update_14)
  else
    ids=(term_ambiguity_11 user_implicit_8 user_implicit_23 term_ambiguity_19 temporal_10 knowledge_update_34)
  fi
  "$py" -B -u -m nlp12_part3.run --domain "$domain" --split dev --retrieve-only \
    --methods "${methods[@]}" --question-ids "${ids[@]}" \
    --config part3/configs/development.json --run-id "$smoke_id"
done

run_id=part3_scope_ablation_dev_repro_$tag
for domain in Finance Technology; do
  "$py" -B -u -m nlp12_part3.run --domain "$domain" --split dev --qa-batch-size 16 \
    --methods "${methods[@]}" --config part3/configs/development.json --run-id "$run_id" \
    --reuse-run-id part3_scope_combination_dev_20261203_v1 \
    --reuse-run-id part3_event_evidence_dev_20261203_v1 --reuse-run-id part3_group_ablation_dev_20261203_v1
done
"$py" -B -m part3.summarize_scope_ablation "results/nlp12/$run_id" \
  results/nlp12/part3_scope_combination_dev_20261203_v1 \
  > "results/nlp12/$run_id/comparison.md"
```

## 事项查询与证据互补对照

以 57/128 的 `hybrid_scope_budget_topic` 为参照。原候选池使用正文 BM25 前 32、E5 前 32 与 57 版已选证据的合集。局部 BM25 查询保留题目所问的动作和实体，剥离 `YYYY-MM-DD` 等格式词与明确的句首背景，再将局部前 32 条按消息 ID 合入同一候选池。

两种替换都从原 BM25 前十出发，固定前五个位置。相关性采用原 BM25/E5 融合分的 0.65、事项 BM25 倒数排名分的 0.35，再加原作用域匹配分。互补性用相同的相关性分，加上相对其余九条消息新增的事项词与所问日期、条件、责任人线索，权重分别为 0.10 和 0.30，并对 E5 高相似度的重复消息按原配置降权。正文中的日期线索须与所问事项词共同出现，相对日期须有原消息时间戳。每轮用其余同一组九条给待换出和待换入消息评分，执行净增最大的替换，最多三次。Qwen3-8B 每题读取十条原始消息，沿用问答和判分协议。

25 道开发时间题中，至少一条已核实支持消息进池的题从 21 道增至 22 道，进池的已核实支持消息从 57 条增至 64 条。两种替换均将前十覆盖从 18 道提高到 21 道，3 道新增命中，0 道丢失命中。两组有 11 道题采用了不同的消息集合，另有 6 道题只改变顺序。原池范围及支持消息的局部和最终名次逐题可查。运行汇总保留检索耗时，首次准备与复用准备后的排序分别随运行方法记录。 [逐题证据命中](results/part3_event_swap_temporal_20261203_v1/coverage.md) · [支持消息标注](configs/event_temporal_support.json)

- Finance `temporal_37` 的原候选池漏掉了 `Msg_25002` 和 `Msg_11576`。事项查询保留 “no gaps reply”，将 `Msg_25002` 排到局部第 2。两组均用它替换了另一群的 UTC 行格式消息 `Msg_22925`，在前十第 10 位拿到 “no gaps” 回复应在周五完成的证据。
- Technology `temporal_10` 的 `Msg_3428` 和 `Msg_3312` 原已在池中。清掉关于 QA 复跑和 Platform 的背景后，事项查询聚焦 enqueue threshold，两条通知组消息均进入前十，补回锁定阈值的周五截止时间。
- Finance `temporal_36` 的周五截止证据 `Msg_23567` 进入扩展池，局部排第 10。两组更换后仍优先采用了同阶段谈周四确认的 `Msg_27082`。日期线索与主题相关性仍可能对准相邻事项的时间。
- Finance `temporal_17` 的两组都换出了 `Msg_23705`，换入了在 7 月 10 日讨论同一事项周五截止的 `Msg_25563`。回答从正确的 7 月 18 日转为信息不足。明确支持 7 月 18 日的 `Msg_24256` 与 `Msg_25347` 仍在第 3、4 位。Finance `temporal_45` 的 `Msg_1755` 从原 BM25 第 6173 升至事项 BM25 第 125，仍在新池之外。

| 方法 | 25 道时间题 | 103 道非时间题 | 128 道开发题 |
| --- | ---: | ---: | ---: |
| 57 版 | 6/25 | 51/103 | 57/128（44.53%） |
| 相关性替换 | 12/25 | 41/103 | 53/128（41.41%） |
| 互补性替换 | 10/25 | 40/103 | 50/128（39.06%） |

时间题分别有 7 道错转对、1 道对转错，以及 6 道错转对、2 道对转错。两组的非时间题各减少 10 和 11 道正确回答，完整开发集保留 57 版作为主线。已核对 384 个问答输入均由原始消息构成，25 道时间题的前十与检索检查一致。 [完整开发集配对结果](results/part3_event_evidence_dev_20261203_v1/comparison.md)

### 复跑事项补证

在远程项目根目录执行，使用新 run-id。第一次命令扫描候选池并记录 57 版的证据，第二次验证同池的两种替换。汇总命令读取开发时间题的支持标注。

```bash
set -e
cd /home/user/projects/GroupMemBench-main
py=/home/user/nlp12/bin/python
pool_id=part3_event_pool_temporal_repro
swap_id=part3_event_swap_temporal_repro
for domain in Finance Technology; do
  mapfile -t ids < <("$py" -B -c 'import json, sys; from pathlib import Path; print(*(json.loads(line)["id"] for line in (Path("splits/nlp12_v1/dev")/sys.argv[1]/"temporal.jsonl").read_text().splitlines()), sep="\n")' "$domain")
  "$py" -B -u -m nlp12_part3.run --domain "$domain" --split dev --retrieve-only \
    --methods hybrid_evidence_pool --question-ids "${ids[@]}" \
    --config part3/configs/development.json --run-id "$pool_id"
done
for domain in Finance Technology; do
  mapfile -t ids < <("$py" -B -c 'import json, sys; from pathlib import Path; print(*(json.loads(line)["id"] for line in (Path("splits/nlp12_v1/dev")/sys.argv[1]/"temporal.jsonl").read_text().splitlines()), sep="\n")' "$domain")
  "$py" -B -u -m nlp12_part3.run --domain "$domain" --split dev --retrieve-only \
    --methods hybrid_evidence_relevance hybrid_evidence_complement --question-ids "${ids[@]}" \
    --config part3/configs/development.json --run-id "$swap_id"
done
"$py" -B -m part3.summarize_event_evidence "results/nlp12/$pool_id" "results/nlp12/$swap_id"
```

本轮时间题的前十覆盖改善后，继续完成整个开发集的问答对照。若复用的历史运行缺失，可省去对应的复用参数。

```bash
run_id=part3_event_evidence_dev_repro
for domain in Finance Technology; do
  "$py" -B -u -m nlp12_part3.run --domain "$domain" --split dev --qa-batch-size 16 \
    --methods hybrid_scope_budget_topic hybrid_evidence_relevance hybrid_evidence_complement \
    --reuse-run-id part3_scope_combination_dev_20261203_v1 --reuse-run-id part3_group_ablation_dev_20261203_v1 \
    --config part3/configs/development.json --run-id "$run_id"
done
"$py" -B -m part3.summarize_event_evidence "results/nlp12/$pool_id" "results/nlp12/$swap_id" \
  --qa-run "results/nlp12/$run_id"
```

## 群组加分对照

2026-12-03 的独立 A/B 实验使用固定开发集。每题将正文 BM25 前 32 和 E5 前 32 合并去重，两组使用同一候选池。内容分沿用归一化的倒数排名融合 `（1/(12+BM25 名次) + 0.65/(12+E5 名次)）÷ (1.65/13)`。主题分沿用局部 BM25 的名次映射 `13/(12+名次)`，局部查询去掉已识别的阶段、群组名称。没有可用局部词时，改用去掉显式用户 ID 的原问题。正文匹配得分为零或负的消息主题分记为零。群组分是该组候选最高两条主题分的均值，只有一条候选时取该条主题分。

A 组 `hybrid_group_content` 使用内容分，B 组 `hybrid_group_bonus` 使用内容分加 `0.10 × 群组分`。两组锁定 BM25 前五个位置，尾部按各自的分数选择五条，其中至少两条来自原 BM25 尾部。每题仍使用十条原始消息及同一套 Qwen3-8B 问答、判分和生成设置。

先检查了 Finance 和 Technology 各三题。候选池有 54–64 条。6 题中 1 题的消息集合发生变化，另有 2 题只改变证据顺序。检查逐题核对了两路前 32 的合集、两组输入、群组分、排序分、锚点和替换上限。 [6 题逐题检索检查](results/part3_group_ablation_smoke_20261203_v1/retrieval_check.md)

### 群组加分结果

| 开发集 | A 组内容分 | B 组加群组分 | B 错转对／对转错 |
| --- | ---: | ---: | ---: |
| Finance | 28/65（43.08%） | 27/65（41.54%） | 2／3 |
| Technology | 16/63（25.40%） | 17/63（26.98%） | 2／1 |
| 合计 | 44/128（34.38%） | 44/128（34.38%） | 4／4 |

B 更换了 28 题的证据，另有 17 题只改变顺序。对阶段名仅出现在一个群的 53 道题，用该群作目标群代理，目标群外的证据槽位从 A 组 58/530 增至 B 组 66/530，3 题减少、8 题增加。题面直接提到群名的 4 道题，两组均有 13/40 个槽位来自被点名群之外。群名有时描述跨群背景，`knowledge_update_34` 的题面提到 NotificationAgent 的前序规则，直接支持新分类的是 MonitoringAgent 的消息。 [准确率、逐题划分与群组计数](results/part3_group_ablation_dev_20261203_v1/comparison.md)

开发题文件提供参考答案。逐条复核 28 道发生证据更换的题，A、B 各有 33 条独有消息。其中 A 独有消息有 3 条直接支持所问事实，B 独有消息有 2 条。四道已有 Part 2 支持标注的题，两组命中完全一致。`Msg_9070` 在两组均排第 1，其余已标注支持消息都在共同候选池之外。 [消息级核对表](results/part3_group_ablation_dev_20261203_v1/evidence_audit.json)

- 改进案例 Technology `knowledge_update_34`。B 用 MonitoringAgent 的 `Msg_2006` 换出 MeetingScheduleAgent 的消息，排第 9。它给出相关 ID 稳定性要求和监控矩阵的三种分类，问答从错转对。另一道 `knowledge_update_18` 找回正确复合键的 `Msg_4930`，两组答复仍被判错。
- 退步案例 Finance `multi_hop_26`。日期格式词 `YYYY-MM-DD` 提高了 Regulatory Compliance Program 的时间戳模板的主题分。该群群组分为 0.964，目标群 Sustainable Finance Strategy 为 0.052。B 把原排第 6、10 位的 `Msg_18023` 和 `Msg_1232` 换成了另一群内部审计消息，答案从正确的 `2025-07-17` 变为信息不足。

准确率保留固定 Qwen 裁判的判定。裁判在 Finance `multi_hop_2` 把 7 月 17 日误作参考日期 7 月 18 日，影响了一道对转错的计数。按单群阶段口径，群外证据增加，整体正确数持平。本轮的两个 run-id 均为开发集运行。

### 复跑群组对照

在 `/home/user/projects/GroupMemBench-main` 中执行，使用新的运行 ID。若复用的开发记录不在实例上，省去对应的 `--reuse-run-id`。

```bash
set -e
py=/home/user/nlp12/bin/python
smoke=part3_group_ablation_smoke_repro
for domain in Finance Technology; do
  if [[ "$domain" == Finance ]]; then
    ids=(knowledge_update_14 multi_hop_26 temporal_17)
  else
    ids=(term_ambiguity_19 term_ambiguity_11 user_implicit_23)
  fi
  "$py" -B -u -m nlp12_part3.run --domain "$domain" --split dev --retrieve-only \
    --methods hybrid_group_content hybrid_group_bonus --question-ids "${ids[@]}" \
    --config part3/configs/development.json --run-id "$smoke"
done
"$py" -B -m part3.summarize_group_ablation "results/nlp12/$smoke" --retrieval-only

run_id=part3_group_ablation_dev_repro
for domain in Finance Technology; do
  "$py" -B -u -m nlp12_part3.run --domain "$domain" --split dev --qa-batch-size 16 \
    --methods hybrid_group_content hybrid_group_bonus --config part3/configs/development.json \
    --reuse-run-id part3_scope_combination_dev_20261203_v1 --reuse-run-id part3_scope_dev_v2 \
    --run-id "$run_id"
done
"$py" -B -m part3.summarize_group_ablation "results/nlp12/$run_id"
```

## 作用域补证与回复链更新

2026-12-03 使用固定的 [48 题开发样本](configs/part2_pilot48.json) 做两轮筛选。每道题以 10 条原始群聊消息作为证据，沿用 Qwen3-8B、E5-base-v2、问答和判分模板及生成设置。人工标记的支持消息用于评估检索结果。

| 方法 | 36 题分层样本判对 | 12 题诊断样本判对 | 合计 | 分层错转对／对转错 | 诊断错转对／对转错 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 原局部查询补证 `hybrid_scope_query` | 19 | 2 | 21 | 0／0 | 0／0 |
| 主题门控 `hybrid_scope_topic` | 19 | 2 | 21 | 2／2 | 0／0 |
| 扩大替换预算 `hybrid_scope_budget` | 20 | 2 | 22 | 1／0 | 0／0 |
| 无显式作用域时的双路补证 `hybrid_scope_consensus` | 18 | 2 | 20 | 1／2 | 1／1 |
| 扩大预算并增加带回退的主题门控 `hybrid_scope_budget_topic` | 21 | 2 | 23 | 2／0 | 0／0 |
| 再加入同作者回复链更新 `repair_update_scope` | 21 | 3 | 24 | 2／0 | 1／0 |

错转对与对转错相对原局部查询补证计算。 [单项对照](results/part3_scope_extensions_pilot_20261203_v1/cohorts.md) · [组合筛选](results/part3_scope_combination_pilot_20261203_v1/cohorts.md)

组合先从题面识别阶段、群组和发言人，沿用原来的作用域匹配权重。用去掉明确阶段名和群组名的查询重跑正文 BM25，正文得分为正且排进前 64 的作用域匹配消息才计入主题覆盖。若启用门控会使原本可从作用域内补齐的位置缺少候选，则用原作用域匹配继续补证。每题先保护 BM25 前 5 条，当有效覆盖少于 3 条时，在后段更换至多 3 条。补证仍使用原融合排名与局部 BM25 排名的 0.65 和 0.35 权重。

对于询问当前规则或最近变更的题，从已选前 6 条及 E5 前 8 条沿真实 `reply_to` 关系搜索至多两跳。检索器只接受同一作者较晚发出且有修订措辞的消息，并核对作用域和检索排名。命中后，若旧消息在证据里，直接替换其位置。若旧消息未入选，则用修订消息替换一个受保护范围之外的 BM25 候选，再把修订排到最前。

Finance 的 `knowledge_update_14` 沿 `Msg_2363 → Msg_2386 → Msg_2649` 找回同一作者的新版 SLA 规则。`Msg_2649` 排第 1，模型答齐以小时数为主、用队列量作次级检查、设容许区间和越界后复验。Technology 的 `user_implicit_8` 原有支持消息 `Msg_5288` 从第 10 位升至第 9 位，修改后的证据集合帮助模型答出解除负载验证阻塞所需的条件。Technology 的 `term_ambiguity_19` 两条已标注支持消息仍未进入前十，局部词法排名分别为 2654 和 3351。

### 完整开发集验证

| 方法 | 48 道筛选题 | 筛选外 80 题 | 完整开发集 |
| --- | ---: | ---: | ---: |
| BM25 | 19/48 | 29/80 | 48/128（37.50%） |
| Dense | 15/48 | 25/80 | 40/128（31.25%） |
| 原局部查询补证 | 21/48 | 31/80 | 52/128（40.62%） |
| 带回退的主题门控和扩大预算 | 23/48 | 34/80 | 57/128（44.53%） |
| 加入回复链更新 `repair_update_scope` | 24/48 | 34/80 | **58/128（45.31%）** |

入选组合相对原方法更换了 25 题的证据，7 道错转对、1 道对转错，净增 6 道。其中筛选外 80 题有 4 道错转对、1 道对转错。Finance 从 31/65 到 32/65，Technology 从 21/63 到 26/63。筛选外的增益来自带回退的主题门控和扩大替换预算。回复链在本轮只额外改变了 Finance 的 SLA 诊断题。三组对照的 384 份答复、证据顺序和裁判结论逐题对上原开发运行。本轮三次运行共核对了 1,024 份逐题记录，每条证据文本均来自原始聊天的标准格式化结果。 [按题型正确数](results/part3_scope_combination_dev_20261203_v1/accuracy_by_type.md) · [配对结果与支持消息名次](results/part3_scope_combination_dev_20261203_v1/cohorts.md)

筛选外的 Technology `term_ambiguity_11` 原有十条证据里有九条匹配 Comment Sync Module 阶段，但它们没有覆盖题目关心的 branch/rebase 归属。主题门控允许补入同阶段的 `Msg_5097` 到第 9 位，找回 repo-integrations 是负责方的证据。同域 `user_implicit_23` 是退步案例。扩大预算补入了同属 EmergencyResponseAgent、同在 Architecture Design 阶段的 `Msg_25243`，模型把接口稳定性当成了所问阻塞原因。说明通知重试边界的 `Msg_1930` 仍在前十。Qwen 对 `knowledge_update_20` 给出了正确判定，实际回答遗漏了将冲突原因设为非面向用户信息的条件。开发集表格保留固定裁判的原判。 [Technology 逐题结果](results/part3_scope_combination_dev_20261203_v1/Technology/)

该轮选出 `hybrid_scope_budget_topic`（57/128）作为开发参照。`repair_update_scope`（58/128）已退出候选。最新决定见 [最终方法与冻结分析对照](#最终方法与冻结分析对照)。

### 复跑本节开发对照

在远程项目根目录执行，每次使用新 run-id。已有记录通过指纹和提示词校验后可复用。

```bash
set -e
py=/home/user/nlp12/bin/python
run_id=part3_scope_combination_dev_repro
for domain in Finance Technology; do
  "$py" -B -u -m nlp12_part3.run --domain "$domain" --split dev \
    --methods bm25 dense hybrid_scope_query hybrid_scope_budget_topic repair_update_scope \
    --qa-batch-size 16 --reuse-run-id part3_scope_dev_v2 \
    --reuse-run-id part3_scope_combination_pilot_20261203_v1 \
    --reuse-run-id part3_scope_extensions_pilot_20261203_v1 \
    --config part3/configs/development.json --run-id "$run_id"
done
"$py" -B -m part3.summarize "results/nlp12/$run_id" --split dev
"$py" -B -m part3.summarize "results/nlp12/$run_id" --split dev --scope-dev-cohorts
```

## 方法筛选

初版完整开发集位于 [results/dev/](results/dev/)，24 题分层小样本位于 [results/pilot/](results/pilot/)。两个领域各从每类开发题抽两道，抽样种子独立于判分，题号保存在 `run_config.json`。

| 24 题小样本的条件 | 判对 |
| --- | ---: |
| BM25 | 11 |
| Dense | 9 |
| 初版回复集合选择 | 8 |
| 混合融合 `hybrid_fusion` | 11 |
| BM25 头部锚定 `hybrid_anchor` | 10 |
| 元数据定向补证 `hybrid_scope` | 12 |
| 混合回复扩展 `hybrid_reply` | 10 |

`hybrid_scope` 保留前六条 BM25 证据。明确阶段、群组或人物证据不足时，用词法与语义融合在尾部补入至多两条匹配消息。它在小样本中相对 BM25 有一道错转对、零道对转错。

扩样保留原 24 题，每个领域的每个题型再抽一题，36 题的题号固定在 [pilot36.json](configs/pilot36.json)。四种补证方法共享触发规则及尾部补证预算，对比融合原分、去掉已匹配阶段和群组名称后的局部词法查询、问题意图提示词和真实回复路径。以下为 Qwen 裁判判对数。 [扩展小样本](results/pilot36/) · [完整开发集复核](results/dev_scope/)

| 方法 | 36 题筛选 | 128 题开发集 |
| --- | ---: | ---: |
| BM25 | 17 | 48 |
| Dense | 15 | 40 |
| 原定向补证 `hybrid_scope` | 19 | 51 |
| 局部查询补证 `hybrid_scope_query` | 19 | **52** |
| 意图补证 `hybrid_scope_intent` | 19 | 51 |
| 回复补证 `hybrid_scope_reply` | 19 | 50 |
| 全局融合同步重排 `hybrid_fusion` | 16 | — |

局部查询补证在完整开发集替换了 15 道题的证据，错转对 4 道，对转错 0 道。其中 2 道净增来自 36 题筛选样本以外。初版回复图和扩展小样本中已有的完全相同问答用于复用，六个完整开发条件合计约 4 分钟。按完整开发集正确数，选局部查询补证作为分析集入选方案。

## 局部查询补证

1. 先取 BM25 前十和 E5 排名。把词法倒数排名与权重为 0.65 的稠密倒数排名相加并归一化，排名的偏移常量为 12。
2. 将题目明确提及的阶段、群组以及发言人作为匹配条件。发言人线索包括显式用户 ID 和由提问者解析的单数第一人称。从语料中可满足的条件计算最高匹配分。阶段、群组和人物的匹配权重分别为 0.23、0.24、0.17。
3. 当原前十对这个最高匹配分的覆盖不足三条时，保留前六条，在尾部替换至多两条低匹配消息。新的证据从最高匹配分的消息中选择。移除题面中已匹配的阶段词和群组词，用剩余词的 BM25 排名提供 0.35 权重，原词法语义融合排名使用 0.65 权重。仍按十条消息交给原问答提示词。

Finance 的 `user_implicit_9` 补入 User_13 在目标阶段发的 `Msg_16823` 和 `Msg_2380`，回答从发布检查改为正确的 UAT 抉择。Technology 的 `user_implicit_23` 补入 User_7 的 `Msg_1930` 和 `Msg_2289`，找回 at-least-once 通知的重试限制。

初版回复图测试被中止。后来冻结的局部查询补证版本完成了单次 43 题对照，BM25、Dense 与该方法均为 13/43。该轮保存在远程 `results/nlp12/part3_quarantined_scope_test_v1`，版本对应 [冻结记录](configs/final_freeze_record.json)。追加的方法只在开发数据上筛选，测试暂停。

## 分析集验证

入选方法在相同的 256 题上与 BM25、Dense 比较。四道开发题的单题校验与原 BM25 的检索证据、回答和裁判输出完全一致。验证模型、语料、提示词、适配代码等指纹后，分析集使用原实验的单题设置复用完全相同的提示。两种基线的 256 个逐题结果均与 Part 1 对上。 [完整分析集](results/analysis_scope/)

| 题型 | 题数 | BM25 | Dense | 局部查询补证 |
| --- | ---: | ---: | ---: | ---: |
| 拒答 | 34 | 23 | 19 | 23 |
| 知识更新 | 40 | 10 | 9 | 10 |
| 多跳 | 54 | 19 | 16 | 19 |
| 时间 | 49 | 14 | 8 | 14 |
| 术语歧义 | 53 | 2 | 9 | 2 |
| 隐含用户指代 | 26 | 12 | 12 | 13 |
| 总体 | 256 | 80（31.25%） | 73（28.52%） | **81（31.64%）** |

局部查询补证改变了 24 题的证据，并重新生成这 24 个答复。Technology 的 `user_implicit_7` 补入 `Msg_83` 和 `Msg_203`，将当前阶段答为正确的 Define Reporting Requirements。相对 BM25 有一道错转对、零道对转错。本轮两域运行合计约 8.6 分钟，PyTorch 峰值显存约 16.18 GiB。原存档中的答案缺少 token 测量，复用行的对应字段保持空值。

## 基于 Part 2 的追加实验

[Part 2 复核](../part2/Part2_Final_Error_Analysis.md)区分了证据没找回、时间或版本错位、条件越界，以及证据已在上下文但回答仍遗漏。追加实验保留 36 道分层开发题，再加入 12 道高信息量诊断题。诊断题选自两个领域的开发集，覆盖拒答、条件替换、时间错位、缺项和作用域错配，标签用于选取诊断样本。 [题目清单](configs/part2_pilot48.json) · [第一轮逐题记录](results/part2_pilot/)

| 条件 | 36 道分层题判对 | 12 道诊断题判对 | 48 题合计 |
| --- | ---: | ---: | ---: |
| BM25 | 17 | 2 | 19 |
| Dense | 15 | 0 | 15 |
| 局部查询补证 | 19 | 2 | 21 |
| 回复链修订替换 `repair_update` | 19 | 2 | 21 |
| 日期锚点补证 `repair_date` | 19 | 2 | 21 |
| 罕见词与条件补证 `repair_coverage` | 19 | 2 | 21 |

首轮修订替换未改变证据。Finance 的 SLA 题中，Dense 种子 `Msg_2363` 可沿 `Msg_2386` 到修订 `Msg_2649`，后者在词法与稠密结果中分别排第 39 和 36 位。四个 BM25 首位证据来自其他群组，原群组门控拦住了这个真实修订。第二轮让无明确群名的题在两种排名均提供支持时，使用可追溯的同作者修订。

日期锚点首轮更换了一题的证据，判分维持原状。缺失条件补证有一道错转对，也有一道对转错。Technology 的 `user_implicit_8` 在局部查询补证下已找回 `Msg_5288`，排在第 10 位，答复仍为信息不足。第二轮加入优先呈现直接证据和相对日期标注，分别观察相同十条证据在顺序与日期信息上的差别。

| 第二轮条件 | 36 道分层题判对 | 12 道诊断题判对 | 48 题合计 |
| --- | ---: | ---: | ---: |
| BM25 | 17 | 2 | 19 |
| 局部查询补证 | 19 | 2 | 21 |
| 修正后的回复链更新 `repair_update` | 19 | 3 | 22 |
| 条件补证 `repair_coverage` | 19 | 2 | 21 |
| 证据优先呈现 `repair_priority` | 18 | 2 | 20 |
| 相对日期标注 `repair_resolved_date` | 21 | 3 | 24 |
| 组合 `repair_update_resolved_date` | 21 | 4 | 25 |

组合的两种改动在小样本上未落在同一道题，25 题由已评估的完全相同提示逐题复用。相对日期标注保留同一组十条证据，只在题面要求日期时，把正文的 today、tomorrow、yesterday 根据本条消息时间戳转换为日历日期。问答和裁判仍使用原提示模板。 [第二轮逐题记录](results/part2_followup/)

Finance 的 SLA 题把真实修订 `Msg_2649` 移到证据首位。回答因此补齐小时数主控、队列量次级检查、容许区间和触发复验。Technology 的 `temporal_34` 用消息时间戳为 tomorrow 提供 2025-07-14 的锚点，回答从信息不足改为该日期。初版冻结测试不参与这些方法的选择。

### 完整开发集复核

| 条件 | 正确数 | 准确率 |
| --- | ---: | ---: |
| BM25 | 48/128 | 37.50% |
| Dense | 40/128 | 31.25% |
| 局部查询补证 | 52/128 | 40.62% |
| 修订替换 | 53/128 | 41.41% |
| 相对日期标注 | 58/128 | 45.31% |
| 组合 | **59/128** | **46.09%** |

组合相对局部查询补证有八道错转对、一道对转错。其中试验小样本以外的 80 道题有四道错转对、一道对转错。组合更换了一题的证据，另有 44 题仅增加日期标注。答题输入从平均约 1,857 token 增至 1,886 token，增幅约 1.6%。六种条件复用已完成的相同提示，两域合计约 4.2 分钟。Finance 的 `term_ambiguity_29` 为新增的退步案例。 [完整开发题及六类汇总](results/dev_part2/)

### 256 题分析集复核

完整分析集使用原有的单题回答和裁判设置。BM25、Dense 和局部查询补证的 256 题证据、回答和裁判结论均逐条对上既有记录。组合版给 76 题增加日期标注，并为这些输入重新生成回答和裁判结论。其余 180 题复用完全相同的问答。两个领域共用约 18.3 分钟，PyTorch 峰值显存分配约 16.21 GiB。 [逐题结果、配置与运行日志](results/analysis_part2/)

| 题型 | 题数 | BM25 | Dense | 局部查询补证 | 组合 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 拒答 | 34 | 23 | 19 | 23 | 23 |
| 知识更新 | 40 | 10 | 9 | 10 | 11 |
| 多跳 | 54 | 19 | 16 | 19 | 20 |
| 时间 | 49 | 14 | 8 | 14 | 21 |
| 术语歧义 | 53 | 2 | 9 | 2 | 5 |
| 隐含用户指代 | 26 | 12 | 12 | 13 | 13 |
| 总体 | 256 | 80（31.25%） | 73（28.52%） | 81（31.64%） | **93（36.33%）** |

组合相对 BM25 有 15 道错转对、2 道对转错，净增 13 道。相对局部查询补证有 14 道错转对、2 道对转错，Finance 净增 5 道，Technology 净增 7 道。回复链替换在分析集中触发 0 次，分析集净增来自相对日期标注。2026-12-02 决定舍弃相对日期标注及包含它的组合，保留本轮历史结果。新增方法尚无测试集结果。

Finance 的 `temporal_41` 中，`Msg_7156` 用 “EOD today” 提出确认积压数和主要瓶颈，以本条消息的时间戳标注 2025-07-25 后，回答从信息不足改为正确日期。同域的 `temporal_4` 在标注后由正确的 2025-07-28 改答 2025-07-27，显示同一阶段出现多个相关日期时，仍可能答错所问动作的期限。术语歧义题是 Dense 表现更好的题型，Dense 答对 9/53，组合答对 5/53。

### 复跑追加实验

从原实验服务器的项目根目录执行。两个命令分别复跑完整开发集和分析集，并使用新的 run-id。已有运行通过模型、提示词和语料指纹检查后，可以复用内容完全相同的问答。缺少已有运行时可省略对应的 `--reuse-run-id`，重新生成问答和评分。

```bash
set -e
py=/home/user/nlp12/bin/python
for domain in Finance Technology; do
  "$py" -B -u -m nlp12_part3.run --domain "$domain" --split dev \
    --methods bm25 dense hybrid_scope_query repair_update repair_resolved_date repair_update_resolved_date \
    --qa-batch-size 16 --reuse-run-id part3_scope_dev_v2 --reuse-run-id part3_part2_followup_v1 \
    --config part3/configs/development.json --run-id part3_part2_dev_repro
done
"$py" -B -m part3.summarize results/nlp12/part3_part2_dev_repro --split dev

for domain in Finance Technology; do
  "$py" -B -u -m nlp12_part3.run --domain "$domain" --split analysis \
    --methods bm25 dense hybrid_scope_query repair_update_resolved_date \
    --qa-batch-size 1 --reuse-run-id part3_scope_analysis_v1 \
    --config part3/configs/development.json --run-id part3_part2_analysis_repro
done
"$py" -B -m part3.summarize results/nlp12/part3_part2_analysis_repro --split analysis
```

## 初版回复图

1. 用原版 E5 余弦分数取 10 个种子。沿群组内真实 `reply_to` 关系扩展父消息与回复，最多走两跳，每节点最多考察四条子回复。候选池上限为 20，扩展不足时用 E5 补足。候选写入种子、边方向和路径。
2. 在候选池中归一化正文余弦分数。问题明确提到用户 ID 或使用单数第一人称时，对相应发言者软加权。题面明确命名群组时优先该群。其余问题由语义候选的排名及阶段匹配估计较弱的群组先验。
3. 逐轮选出边际分最高的证据。得分加上与已选消息的真实回复补证价值。若入选消息的同一作者在后续一至两跳里用修订措辞更新规则，给该回复额外分数。减去与已选消息的最大 E5 近重复惩罚。每轮保存分项，分数相同时按原消息行号决胜。

| 方法 | 候选与排序 |
| --- | --- |
| `bm25` | 正文 BM25，原前十 |
| `dense` | 正文 E5，原前十 |
| `dense_rerank` | E5 前 20 加发言人及群组软重排 |
| `reply_rerank` | 有界回复扩展，静态软重排 |
| `reply_set` | 与 `reply_rerank` 共用候选池，使用集合边际分 |

## 开发决策

六道原版 Dense GPU 小测的证据、答案和裁判标签与历史存档一致。合成单测检查回复方向、跨群隔离、跳数、子节点上限、去重、确定性排序以及问答与裁判提示词。

开发集检索小测中，Finance `knowledge_update_14` 的旧规则 `Msg_2363` 通过 `Msg_2386` 连接到更新 `Msg_2649`。使用 0.18、0.30、0.42 的普遍回复奖励时，更新都进入候选池但未进入前十。保留 0.18 的回复奖励并使用 0.24 的同作者后续修订奖励后，更新升至第 9 位。Technology `term_ambiguity_19` 的两个目标证据都在原 Dense 种子的两跳之外，这一例保留用于分析错误的候选起点。

批处理与原循环的提示词、提取和判分经逐字校验。GPU 小测的八道 Dense 题选中同样的消息，八个裁判标签一致，原始答案文本有六条发生变化。因此初版五个开发条件均使用同一套批处理实现复跑。每批至多 16 题，完全相同的提示词可以复用模型输出。

## 复跑入选方案的开发对照

从项目根目录执行。命令适用于原实验服务器，其他 Linux GPU 环境可将 `py` 改为自己的解释器，并准备下方引用的开发运行。使用新的运行标识。

```bash
py=/home/user/nlp12/bin/python
"$py" -B -m unittest discover -s nlp12_local/tests -v
"$py" -B -m unittest discover -s nlp12_part3/tests -v

for domain in Finance Technology; do
  "$py" -B -u -m nlp12_part3.run --domain "$domain" --split dev \
    --methods bm25 dense hybrid_scope hybrid_scope_query hybrid_scope_intent hybrid_scope_reply --qa-batch-size 16 \
    --reuse-run-id part3_dev_20261201_v1 --reuse-run-id part3_hybrid_pilot_20261201_v1 \
    --reuse-run-id part3_pilot36_v1 --config part3/configs/development.json --run-id part3_scope_dev_repro
done
"$py" -B -m part3.summarize results/nlp12/part3_scope_dev_repro --split dev
```

各条件使用相同的冻结题目、完整聊天库、提示词、16,384 token 输入限制、512 token 回答上限、256 token 裁判上限及贪心解码。参考答案仅出现在评分阶段，人工支持消息只用于离线诊断。

## 初版回复图的开发集结果

[完整开发结果](results/dev/)包含 Finance 65 题、Technology 63 题及五种方法的 640 条记录。表中各项为 Qwen 裁判判对数。

| 题型 | 题数 | BM25 | Dense | 人物／群组重排 | 回复链静态重排 | 集合选择 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 拒答 | 17 | 14 | 11 | 12 | 11 | 13 |
| 知识更新 | 21 | 9 | 7 | 8 | 8 | 9 |
| 多跳 | 26 | 8 | 9 | 7 | 7 | 7 |
| 时间 | 25 | 6 | 5 | 5 | 5 | 3 |
| 术语歧义 | 27 | 6 | 4 | 4 | 4 | 5 |
| 隐含用户指代 | 12 | 5 | 4 | 5 | 4 | 5 |
| 总体 | 128 | 48（37.50%） | 40（31.25%） | 41（32.03%） | 39（30.47%） | 42（32.81%） |

逐题核对确认两种回复图方法在 128 题上共享同一候选池。与静态重排相比，集合选择有 10 道错转对、7 道对转错。与 Dense 相比为 10 道错转对、8 道对转错。集合选择在 71 道题中选入至少一条沿回复边加入的候选，4 道题选入了获得同作者修订奖励的消息。时间题从 Dense 的 5/25 降到 3/25。

| 案例 | 逐题证据 |
| --- | --- |
| Finance 开发集 `knowledge_update_14` | `Msg_2363 → Msg_2386 → Msg_2649` 将同作者的修订带到第 9 位。Dense 判错，集合选择判对，答案包含队列量、容许区间与重新验证，但仍保留旧规则的措辞。 |
| Finance 开发集 `multi_hop_33` | Dense 将第三方答成 Procurement，集合选择答出 Product，与参考答案一致。Part 2 开发集中标为人物或作用域错配的七道 Dense 题，在本轮 Dense 中均判错，其中这一道在集合选择下判对。 |
| Technology 开发集 `term_ambiguity_19` | 两个可独立支持答案的 CodeReviewAgent 消息 `Msg_6252`、`Msg_6929` 都未进入新方法的候选池。模型仍回答了另一群组的签核条件。 |
| Technology 开发集 `temporal_30` | Dense 与集合选择使用相同的十条消息，次序改变后，回答由正确的 `2025-07-21` 变为信息不足。 |
| Technology 分析集 `user_implicit_27` | 取证追踪确认 `Msg_513` 的父消息 `Msg_224` 由 User_9 发出。Dense 未取到，静态重排排第 7，集合选择排第 4。这条诊断只运行检索。 |

两域开发复跑共约 36.0 分钟，PyTorch 峰值显存分配为 24.43 GiB。同一问答提示复用 160 次。按 128 题加权，Dense 和集合选择的平均排序耗时分别约 8.66 和 10.04 毫秒，每题 E5 查询编码均约 13.69 毫秒。两种方法平均答题输入各约 1,883 和 1,881 个 token。

[初版冻结记录](configs/initial_freeze_record.json)保留了回复图版本的代码和开发结果摘要。
