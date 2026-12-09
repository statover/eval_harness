# examples —— 一次真实评测的完整产物

本目录保存了一次真实运行的输入与输出，用来展示「评测 → 报告 → 版本对比」这条链路长什么样。
**不需要重新跑一遍，打开就能看懂。**

## 文件说明

| 文件 | 是什么 |
|------|--------|
| `results_judge_v1.jsonl` | 优化前（v1）的逐题评测结果，30 条用例 |
| `results_judge_v2.jsonl` | 优化后（v2）的逐题评测结果，30 条用例 |
| `report_judge_v2.md` | 由 v2 结果自动生成的 Markdown 评测报告，含分类准确率与错题详情 |
| `diff_judge_v1_vs_v2.md` | v1 与 v2 的版本回归对比报告：核心指标 / 标签准确率 / 错题变化 / 结论 |

每条 jsonl 记录的字段：

```json
{"id": "q001", "question": "...", "answer": "...", "pass": true, "score": 1.0, "reason": "...", "latency": 1.32, "tags": ["in_doc", "easy", "basic"]}
```

## 这两次运行之间改了什么

v1.2 修复了 **LLM 评委分数未回填** 的 bug：此前评委算出了分数却没有写回 `score` 字段，导致平均得分恒为 0、通过判定随之失真。

修复之后的实测变化（完整报告见 `diff_judge_v1_vs_v2.md`）：

| 指标 | v1 | v2 | 变化 |
|------|----|----|------|
| 通过数 | 12 | 16 | **+4** |
| 准确率 | 40.0% | 53.3% | **+13.3%** |
| 平均得分 | 0.233 | 0.567 | **+0.334** |
| 平均耗时 | 1.76s | 2.42s | +0.66s |

- ✅ 优化后做对的题：`q002, q010, q023, q024, q028`（5 道）
- ❌ 优化后做错的题：`q029`（1 道，需确认是否为随机性导致）
- ⚠️ 两次都做错的题：13 道（集中在 `advanced` 与 `in_doc`，与「测试集/语料不匹配」问题相关，见主 README 的「已知局限」章节）

## 如何复现这两份产物

```bash
# 1) 生成评测报告（从 v2 结果）
python -c "import report; report.main('examples/results_judge_v2.jsonl','LLM评委评分器','examples/report_judge_v2.md')"

# 2) 生成版本对比报告（v1 vs v2）
python -c "import diff; diff.main('examples/results_judge_v1.jsonl','examples/results_judge_v2.jsonl','examples/diff_judge_v1_vs_v2.md')"
```

## 说明

- 本目录只保留**一次有代表性的运行**，避免仓库被运行产物撑爆；其余批次的结果仍由 `.gitignore` 排除在版本控制之外。
- 这两份 jsonl 是历史运行快照，重新跑 `runner.py` 会因模型随机性产生细微差异，属正常现象。
