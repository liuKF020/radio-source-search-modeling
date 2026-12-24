# 实验数据来源 / Archived experiment data

## README 使用的配对结果

| 问题 | 原始记录 | 场景种子 | 策略 |
|---|---|---|---|
| Q3 | `B_Q3_Q4_v3/experiments/q3_holdout200/runs.jsonl` | 40000–40199 | `baseline`、`release` |
| Q4 | `B_Q4_Rebuild/experiments/holdout_200/runs.jsonl` | 60000–60199 | `baseline`、`release`、`phase_route` |

每例时间为 `avg = T/K`，表格报告场景均值；按 `seed` 配对，并核对 `case_fingerprint` 相同。节省量为 `baseline.avg - candidate.avg`。

README 的 95% 区间为 10,000 次按案例重采样的配对 bootstrap 百分位区间。Q3 使用随机种子 20260912，Q4 使用 731159；胜/平/负以 1e-8 秒/源为平局容差。均值、区间与胜平负已从上述 JSONL 重新计算并与归档汇总核对。

These are paired local-simulator comparisons, not official competition runs. Confidence intervals are unadjusted for multiple comparisons and model selection.

## 历史测试与演练 / Historical test and rehearsal summaries

| 记录 / Record | Q3 (s/source) | Q4 (s/source) |
|---|---:|---:|
| 三组正式测试平均耗时 / Mean over three official runs | 237.71 | 475.57 |
| 正式测试前 16 源单次完整模拟演练 / Single 16-source simulator rehearsal | 178.68 | 347.54 |

正式测试数值来自比赛期间汇总记录，原始日志未保留，因此不可由本仓库复算。[`archived_rehearsal_summary.csv`](../results/archived_rehearsal_summary.csv) 保存两条演练汇总；两局均清除 16/16 个源，但每问只有一个场景，原始逐动作日志未归档。这些历史记录不属于 200 例配对评估。

The official-run aggregates cannot be recomputed because the original logs are unavailable. Both single-scenario rehearsals cleared all 16 sources; these are historical local-simulator records, not official results or part of the 200-case paired evaluation.

## 开发、回归与评估

- Q3 `q3_old200`：种子 21000–21199，旧案例/回归记录。目录名本身不足以证明它是唯一调参集。
- Q4 `development_selected`：种子 50000–50023，共 24 个开发场景，不同候选保留的案例数不完全相同；`analysis.json` 中记录了包括 `phase_route` 在内的候选比较。
- Q4 `previous_200`：种子 21000–21199，用于旧案例对照。
- `holdout` 是原始归档命名。200 例场景也出现在后续消融或参数敏感性分析中；现有材料无法证明它们在所有方案决策中都保持未使用。

Development and evaluation records have distinct scenario seeds, but that alone does not prove a strictly untouched holdout protocol. The archive does not establish the full chronology of parameter freezing and result inspection.

历史配对结果沿用 `baseline`、`release`、`phase_route` 等原始策略名称；当前求解器使用 `final` 等配置名。不能仅凭名称认定当前配置与历史对照策略完全相同。

Historical comparisons retain the original strategy labels. Current solver configuration names such as `final` do not by themselves establish an exact match to those historical configurations.

## 为什么有三种 Q4 节省量

| 归档位置 | 比较 | 基线/参考均值 | 候选均值 | 节省（秒/源） |
|---|---|---:|---:|---:|
| `B_Q3_Q4_v3/results/summary.csv` 与 `paired_summary.csv` | 旧版 Q4 baseline → release | 454.756535 | 451.800293 | 2.956243 |
| `B_Q4_Rebuild/results/paired_summary.csv` | 重建 Q4 baseline → release | 462.006337 | 459.402065 | 2.604273 |
| `B_Q4_Rebuild/results/paired_summary.csv` | 重建 Q4 baseline → phase_route | 462.006337 | 457.785930 | 4.220408 |

前一文件夹同时包含 Q3 和旧版 Q4 的汇总，但当前导出未保留其中旧版 Q4 的逐例 JSONL。旧版 2.956243 只能由已保留的均值差核对，不能在本仓库逐例复算。README 的 Q4 仅使用 `B_Q4_Rebuild`，不能将两个版本的基线、区间或胜负数混用。旧版与重建版的全部差异没有完整归档，不能仅凭文件名确定差异原因。

## 额外 Q3 基线

`q3_external_200_baseline.jsonl` 保存种子 80000–80199 的 200 例基线记录，平均 232.059747 秒/源。原项目附录将它用于组合参数微调方案的额外对照评估；当前仓库仅保留基线这一侧，未保留相同场景的候选逐例记录。因此它作为历史参考保留，不用于 README 的配对改进或置信区间计算，也不能与 40000–40199 的候选直接配对。

This baseline-only archive is historical context, not an additional paired validation of the reported method.

## 其他目录

`stress_constant`、`stress_smooth`、`stress_min_radius` 保存压力场景；`inner_clear_timing` 保存 Q4 分阶段清除时机分析。它们与项目相关，但不与主结果的 200 例合并计算平均值。
