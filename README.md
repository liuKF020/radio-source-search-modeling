# 无线电干扰源定位与搜索：数学建模项目

> Regional localization and route planning for radio interference sources under bounded bearing error.

本项目围绕无线电干扰源的区域定位、反馈观测点选择与机器人搜索清除展开。仓库保留了完整论文、XeLaTeX 源码、核心求解器、局部仿真实验与覆盖证书，适合用于查看建模思路和复核关键结论。

**[阅读完整论文（PDF）](paper.pdf)**

## 问题与方法

| 问题 | 目标 | 核心方法 |
|---|---|---|
| 问题一 | 在测向误差下确定干扰源可能区域 | 枚举边界交点、重建可行域凸包，并计算区域直径 |
| 问题二 | 选择第二观测点以缩小最坏定位误差 | 构造安全观测域，对反馈分区逐一计算最坏情形上界 |
| 问题三 | 搜索并清除全向干扰源 | 七点覆盖扫描、候选区域更新与逐次动态重规划 |
| 问题四 | 搜索具有未知发射方向的干扰源 | 21 点两层扫描布局、方向反馈利用与访问顺序重排 |

## 主要结果

| 项目 | 结果 |
|---|---:|
| 问题一：两组定位区域直径 | 34.9208 m；48.9413 m |
| 问题三：3 组正式测试平均耗时 | 237.71 s/源 |
| 问题三：200 组本地测试 | 全部完成；233.63 s/源 |
| 问题四：3 组正式测试平均耗时 | 475.57 s/源 |
| 问题四：200 组本地测试 | 全部完成；457.79 s/源 |

上述正式测试结果来自比赛期间保存的汇总记录；仓库中未包含比赛服务器和原始正式 `.jlog`，因此不能在当前归档中重新运行正式测试。200 组结果来自仓库内的本地模拟器和归档数据。

问题四另提供 21 个观测点的机器可检验证书。在目标圆盘半径 1800 m、无线电保证作用半径 1000 m 的设定下，证书通过精确整数距离、凸性、矩形包含和完整空间细分检查。

## 仓库结构

| 路径 | 内容 |
|---|---|
| `paper.pdf` | 编译完成的 90 页论文 |
| `main.tex`, `sections/` | 论文主文件与分章节源码 |
| `figures/`, `tables/` | 论文图表及其 LaTeX/PDF 资源 |
| `appendix_data/`, `generated_appendix/` | 附录材料与代码摘录 |
| `support/solvers/` | 问题一至问题四的核心算法 |
| `support/experiments/` | 本地模拟器、批量实验与分析脚本 |
| `support/data/`, `support/results/` | 归档实验记录与汇总结果 |
| `support/certificates/` | 问题四覆盖证书及扫描点配置 |
| `support/plots/`, `support/scripts/` | 绘图和论文数据整理脚本 |

更细的支撑材料说明见 [`support/README.md`](support/README.md)。

## 快速验证

### 1. 编译论文

需要 XeLaTeX、`ctex`、TikZ/PGFPlots 与 DejaVu Sans Mono 字体。

```bash
xelatex -interaction=nonstopmode -halt-on-error main.tex
xelatex -interaction=nonstopmode -halt-on-error main.tex
```

生成的 `main.pdf` 应为 90 页。仓库中的 `paper.pdf` 是已验证的编译结果。

### 2. 安装 Python 依赖

建议使用 Python 3.10 或更新版本，并在虚拟环境中执行：

```bash
python -m pip install -r requirements.txt
```

### 3. 检查问题四覆盖证书

```bash
python support/scripts/verify_q4_certificate.py
```

验证成功时会输出 `exact_integer_verification_passed: true`，并报告 5,916 个已认证网格块和 15,093 个搜索树节点。

### 4. 运行问题二求解器

快速冒烟测试：

```bash
python support/solvers/q2_feedback_bounds.py --grid-steps 200 --search-angle-step 5 --verify-angle-step 2
```

完整默认精度计算量更大，可直接运行：

```bash
python support/solvers/q2_feedback_bounds.py
```

## 可复现范围与限制

- 可以复现论文编译、问题二求解流程、问题四覆盖证书验证，以及仓库所含本地模拟器上的实验。
- 可以查看问题三、问题四的归档 JSONL/CSV 数据与汇总结果。
- 比赛官方模拟器、正式运行的原始 `.jlog` 和旧材料清单中提到的部分问题一输入文件未随当前导出保留，因此无法从本仓库端到端重放正式服务器测试。
- 本地模拟器用于算法比较和压力测试，不应与官方测试环境视为完全等价。

## AI 工具使用说明

本项目在代码辅助、实验分析和初稿整理中使用了生成式 AI；核心模型、算法选择、结果核验与最终修改由团队完成。完整披露见 [`support/AI工具使用详情.md`](support/AI工具使用详情.md)。

