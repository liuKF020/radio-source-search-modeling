# 项目材料说明

本目录是 2026 年全国大学生数学建模竞赛 B 题项目的算法与实验归档。

| 路径 | 内容 |
|---|---|
| `solvers/` | 区域定位、反馈观测和搜索策略实现 |
| `experiments/` | 本地模拟器、批量运行入口及消融/参数分析 |
| `data/` | 问题三、四的原始实验记录与分析数据 |
| `results/local_summary.csv` | README 中本地实验结论的统一索引 |
| `results/paired_comparison.csv` | 基线对照、配对节省、95% 区间与胜平负 |
| `data/README.md` | 数据来源、版本区别和评估集使用说明 |
| `certificates/q4/` | 21 点扫描布局与覆盖证书 |
| `scripts/verify_q4_certificate.py` | 覆盖证书独立验证入口 |
| `run_q3.sh`, `run_q4.sh` | 连接相应模拟器时使用的 Bash 客户端入口 |
| `AI工具使用详情.md` | 生成式 AI 使用披露 |

## 环境

从仓库根目录执行：

```bash
python -m pip install -r requirements.txt
```

完整求解器与本地模拟实验需要安装 `requirements.txt` 中列出的 NumPy、SciPy 和 Shapely。

## 数据边界

比赛官方模拟器不在本仓库中。正式运行的原始 `.jlog` 和部分早期输入也未完整保留，因而无法重放服务器交互。`data/` 保存本地实验数据；正式测试数字仅来自比赛期间留存的汇总记录。

