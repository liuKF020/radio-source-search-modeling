# 本地实验脚本

本目录包含问题一的蒙特卡洛脚本，以及问题三、四的本地模拟、批量运行和结果分析程序。

## 主要文件

| 文件 | 用途 |
|---|---|
| `q1_monte_carlo.py` | 问题一定位区域的蒙特卡洛实验 |
| `simulator.py` | 问题三、四的本地模拟环境 |
| `run.py` | 批量运行不同问题和算法变体 |
| `summarize.py` | 汇总批量实验结果 |
| `analyze_q3_ablation.py` | 问题三消融实验分析 |
| `analyze_q4_comparisons.py` | 问题四策略对比分析 |

安装依赖后，可通过各脚本的 `--help` 查看当前参数：

```bash
python support/experiments/run.py --help
python support/experiments/q1_monte_carlo.py --help
```

归档数据位于 `support/data/`，当前保留的汇总材料位于 `support/results/`。旧提交说明中出现过的部分输出目录没有随 Overleaf 导出保留，因此本说明不把它们列为仓库现有内容。

