# 无线电干扰源定位与搜索

> 2026 年全国大学生数学建模竞赛 B 题项目：在有界测向误差下，对无线电干扰源进行区域定位、观测点选择与机器人搜索清除。

这个仓库用于展示项目的建模思路、算法实现、仿真实验和验证方法，而不是复现论文的写作与排版过程。最终参赛论文仅作为完整成果参考：**[阅读论文 PDF](paper.pdf)**。

## 项目概览

题目由四个逐步扩展的问题组成：从单个干扰源的误差区域计算出发，进一步研究反馈观测点选择，并最终处理机器人对全向、定向干扰源的搜索与清除。

| 问题 | 任务 | 主要方法 | 代码入口 |
|---|---|---|---|
| 问题一 | 根据带误差的方位角确定干扰源区域 | 半平面/扇形约束求交、边界交点枚举、凸包直径 | `support/solvers/q1_intersection.py`、`radio_locator/geometry.py` |
| 问题二 | 选择第二观测点，缩小最坏定位误差 | 安全观测域、反馈角分区、最坏情形上下界搜索 | `support/solvers/q2_feedback_bounds.py` |
| 问题三 | 搜索并清除全向干扰源 | 七点覆盖扫描、可行域更新、动态路径重规划 | `support/solvers/radio_search/q3.py` |
| 问题四 | 搜索具有未知发射方向的干扰源 | 21 点认证扫描布局、方向状态更新、访问顺序重排 | `support/solvers/radio_search/q4.py` |

## 算法流程

1. 将测向误差转化为几何可行域，而不是直接估计单个坐标点。
2. 用可行域的直径或覆盖圆半径度量最坏定位误差。
3. 在后续观测中，根据反馈持续收缩候选区域并更新搜索顺序。
4. 将移动、扫描、清除和失败操作统一计入时间代价，比较不同策略。
5. 对问题四的固定扫描布局额外生成覆盖证书，避免只依赖随机仿真说明有效性。

## 主要结果

| 项目 | 结果 |
|---|---:|
| 问题一：两组定位区域直径 | 34.9208 m；48.9413 m |
| 问题三：3 组正式测试平均耗时 | 237.71 s/源 |
| 问题三：200 组本地测试 | 全部完成；233.63 s/源 |
| 问题四：3 组正式测试平均耗时 | 475.57 s/源 |
| 问题四：200 组本地测试 | 全部完成；457.79 s/源 |

问题四的 21 点布局还提供机器可检验的覆盖证书。在目标区域半径 1800 m、保证作用半径 1000 m 的条件下，证书通过精确整数距离、凸性、矩形包含与完整空间细分检查。

## 仓库结构

| 路径 | 内容 |
|---|---|
| `support/solvers/` | 问题一至问题四的核心算法实现 |
| `support/experiments/` | 本地模拟器、批量实验和消融分析 |
| `support/data/` | 问题三、四的归档 JSONL/CSV/JSON 数据 |
| `support/results/` | 当前保留的实验结果摘要 |
| `support/certificates/` | 问题四扫描点配置与覆盖证书 |
| `support/plots/` | 结果分析与可视化脚本 |
| `figures/` | 已导出的主要结果图 |
| `paper.pdf` | 最终参赛论文，仅作为项目成果参考 |

详细说明见 [`support/README.md`](support/README.md)。

## 快速开始

建议使用 Python 3.10 或更新版本，并在虚拟环境中安装依赖：

```bash
python -m pip install -r requirements.txt
```

### 验证问题四覆盖证书

```bash
python support/scripts/verify_q4_certificate.py
```

成功时应输出：

```text
"exact_integer_verification_passed": true
```

本证书包含 5,916 个认证网格块，完整验证树包含 15,093 个节点。

### 运行问题二快速测试

```bash
python support/solvers/q2_feedback_bounds.py --grid-steps 200 --search-angle-step 5 --verify-angle-step 2
```

这是一组低分辨率冒烟测试，用于检查求解流程。完整默认精度计算量更大：

```bash
python support/solvers/q2_feedback_bounds.py
```

### 查看本地实验入口

```bash
python support/experiments/run.py --help
python support/experiments/q1_monte_carlo.py --help
```

## 可复现范围

- 可以复核运行问题一、问题二的几何算法和问题四覆盖证书。
- 可以使用仓库内的本地模拟器运行问题三、问题四，并查看归档实验数据。
- 比赛官方模拟器、正式运行的原始 `.jlog` 和部分早期输入没有随原项目完整保留，因此无法端到端重放正式服务器测试。
- 本地模拟器用于开发、比较与压力测试，不应视为与官方环境完全等价。

## AI 工具使用说明

项目在代码辅助、实验分析和初稿整理中使用了生成式 AI；核心模型、算法选择、结果核验与最终修改由团队完成。完整披露见 [`support/AI工具使用详情.md`](support/AI工具使用详情.md)。

