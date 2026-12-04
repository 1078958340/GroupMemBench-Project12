# Part 1 基线复现

[results/dev/](results/dev/) 包含 128 道开发题，[results/analysis/](results/analysis/) 包含 256 道分析题。Finance 和 Technology 的每个目录都有运行配置、依赖版本、总体与六类题型的汇总，以及两种方法的逐题结果。

| 题型 | 开发 BM25 | 开发 Dense | 分析 BM25 | 分析 Dense |
| --- | ---: | ---: | ---: | ---: |
| 拒答 | 15/17 | 12/17 | 23/34 | 19/34 |
| 知识更新 | 8/21 | 8/21 | 10/40 | 9/40 |
| 多跳 | 8/26 | 8/26 | 19/54 | 16/54 |
| 时间 | 5/25 | 6/25 | 14/49 | 8/49 |
| 术语歧义 | 6/27 | 4/27 | 2/53 | 9/53 |
| 用户隐含 | 5/12 | 4/12 | 12/26 | 12/26 |
| 总体 | 47/128（36.72%） | 42/128（32.81%） | 80/256（31.25%） | 73/256（28.52%） |

这些分数来自 Part 1 的单题 Qwen3-8B 评测。两套基线共 768 份答案。Part 2 对同一批原始答复独立复核。Part 3 另外以统一批量设置复跑基线，与最终方法在同一轮对照。 [Part 2 错误分析](../part2/Part2_Final_Error_Analysis.md) · [Part 3 最终评测](../part3/README.md)

从仓库根目录执行。使用 Linux GPU 环境与本地模型，新实验采用新 `run-id`。

```bash
run_tag=$(date +%Y%m%d_%H%M%S)
for split in dev analysis; do
  for domain in Finance Technology; do
    python -B -u -m nlp12_local.run_baselines \
      --domain "$domain" --split "$split" --method both \
      --per-type 0 --top-k 10 --run-id "part1_${split}_repro_$run_tag"
  done
done
```

BM25 和 Dense 对正文进行检索，再由官方格式器添加发言人、群组、时间与回复元数据。Dense 使用 E5 的 query/passage 前缀、平均池化、L2 归一化和余弦相似度。答题上限 512 个 token，裁判上限 256 个 token，输入上限 16,384 个 token，关闭 thinking，使用贪心解码。
