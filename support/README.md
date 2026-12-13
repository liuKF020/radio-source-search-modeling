# 项目材料说明

本目录是 2026 年全国大学生数学建模竞赛 B 题项目的算法与实验归档。

## 目录

| 路径 | 内容 |
|---|---|
| `solvers/` | 区域定位、反馈观测和搜索策略实现 |
| `experiments/` | 本地模拟器、批量运行入口及消融/参数分析 |
| `data/` | 问题三、四的部分原始实验记录与汇总数据 |
| `results/` | 当前保留的问题三、四结果摘要 |
| `certificates/q4/` | 21 点扫描布局与覆盖证书 |
| `plots/` | 算法结果的分析和可视化脚本 |
| `scripts/verify_q4_certificate.py` | 覆盖证书独立验证入口 |
| `run_q3.sh`, `run_q4.sh` | 搜索客户端的 Bash 启动入口 |
| `AI工具使用详情.md/.pdf` | 生成式 AI 使用披露 |

## 环境与检查

```bash
python -m pip install -r requirements.txt
python scripts/verify_q4_certificate.py
python solvers/q2_feedback_bounds.py --grid-steps 200 --search-angle-step 5 --verify-angle-step 2
```

完整求解器与本地模拟实验需要安装 `requirements.txt` 中列出的 NumPy、SciPy 和 Shapely。

## 数据边界

比赛官方模拟器不在本仓库中。正式运行的原始 `.jlog` 和部分早期输入也未随原项目完整保留，因而无法重放服务器交互。`data/` 与 `results/` 仅描述当前实际归档的本地实验数据和摘要。

