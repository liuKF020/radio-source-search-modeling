# 无线电干扰源定位与搜索

> 2026 年全国大学生数学建模竞赛 B 题项目：在有界测向误差下，对无线电干扰源进行区域定位、观测点选择与机器人搜索清除。

**[English overview and code guide](README.en.md)**

Radio-source localization and online search under bounded bearing error. This team project combines feasible-region geometry, worst-case observation planning, and coverage-aware routing. On paired 200-case local evaluations, Q3 saves **7.92 s/source** over its baseline (95% bootstrap CI **[6.24, 9.56]**); Q4's `phase_route` saves **4.22 s/source** (**[2.48, 6.02]**). These are unadjusted comparisons on archived evaluation sets, not a claim of untouched final-test performance. See the English overview for methods, strategy names, and evaluation context.

本仓库整理团队项目成果。

## 问题抽象

项目研究的不是单次“猜坐标”，而是在不确定观测下维护一个包含真实干扰源的**可行区域**，再据此决定下一次观测或清除动作。

搜索阶段的主要设定包括（问题一仅使用测向角域约束，不附加 1800 m 圆盘限制）：

- 干扰源位于半径 1800 m 的圆形区域内；
- 测向角存在约 ±1° 的有界误差；
- 接收半径随干扰源而变化，局部模拟中取 1000–1500 m；
- 问题四进一步允许干扰源只向一个半平面发射；
- 机器人需要同时权衡定位精度、覆盖保证、行驶距离和操作次数。

局部模拟器采用统一时间代价：

$$
T=\frac{L}{5}+5M+S+5K+3F,
$$

其中 $L$ 为移动距离，$M$ 为观测次数，$S$ 为换频次数，$K$ 为成功清除数，$F$ 为失败清除次数。最终比较指标为平均每个干扰源的处理时间 $T/K$。

## 建模主线

```mermaid
flowchart TD
    A[带误差的方位观测] --> B[构造干扰源可行域]
    B --> C[计算区域直径与最坏误差]
    C --> D[选择下一观测位置]
    D --> E[根据正负反馈更新可行域]
    E --> F[联合规划扫描与清除路线]
```

四个问题沿同一条主线逐步增加难度：

| 问题 | 核心问题 | 方法 |
|---|---|---|
| 问题一 | 有界测向误差下，干扰源可能在哪里 | 角域求交、凸包重建、区域直径与直径圆 |
| 问题二 | 第二次观测应该放在哪里 | 安全观测域、反馈角分区、极小化最坏定位误差 |
| 问题三 | 如何搜索多个全向干扰源 | 七点覆盖扫描、可行域递推、动态路径重规划 |
| 问题四 | 发射方向未知时如何保证发现 | 21 点认证布局、方向状态更新、外圈路线重排 |

## 问题一：区域定位

一次方位观测 $(p_i,\theta_i)$ 将源位置约束在角域

$$
S_i=\left\{x:\left|\operatorname{angle}(x-p_i)-\theta_i\right|\leq\varepsilon\right\},
$$

多次观测后的可行域为 $\mathcal F=\bigcap_i S_i$。

算法枚举所有角域边界射线的交点，筛除不满足全部观测约束的点，再对剩余点构造凸包。若各角域仍有共同的向前方向，则判定区域无界；否则遍历凸包顶点对得到

$$
D=\max_{u,v\in\mathcal F}\|u-v\|,
$$

并检查对应直径圆能否覆盖整个可行域。两个示例的区域直径分别为 34.9208 m 和 48.9413 m。

核心实现：

- [`geometry.py`](support/solvers/radio_locator/geometry.py)：角域求交、凸包、无界性与直径计算；
- [`q1_intersection.py`](support/solvers/q1_intersection.py)：JSON 输入接口；
- [`q1_case_a.json`](examples/q1_case_a.json) 与 [`q1_case_b.json`](examples/q1_case_b.json)：两组几何示例。

## 问题二：反馈观测点选择

第二观测点首先必须位于安全区域内，保证从该位置仍能接收到信号。对于候选位置 $q$，算法枚举所有可能的第二次反馈角，将首次可行域继续切分，并计算每个反馈分支的区域直径上界：

$$
q^*=\arg\min_{q\in\mathcal Q_{\mathrm{safe}}}
\max_{\phi}\operatorname{diam}\bigl(\mathcal F_1\cap S(q,\phi)\bigr).
$$

实现中同时比较人工基线、解析候选点和多尺度网格搜索结果，并为最坏直径给出上界、下界见证点和覆盖圆半径。

核心实现：[`q2_feedback_bounds.py`](support/solvers/q2_feedback_bounds.py)。

## 问题三：全向干扰源搜索

问题三将静态定位扩展为在线决策。中心点加六个环形点构成初始覆盖布局；每次观测后，对每个已发现频段维护独立可行域：

- 收到方位角时，用角域和接收圆继续求交；
- 未收到信号时，从候选区域中排除当前接收圆；
- 可行域足够小时插入清除任务；
- 每次状态变化后，重新优化扫描点与清除点的访问顺序。

路线部分采用增量插入与局部改进，并通过“配对观测”和可行域形变提升定位效率。消融实验分别关闭这两个组件，比较其对平均时间的影响。

主要实现：

- [`core.py`](support/solvers/radio_search/core.py)：几何状态、代表点与开放路径；
- [`strategy.py`](support/solvers/radio_search/strategy.py)：滚动搜索策略与可行域更新；
- [`routing.py`](support/solvers/radio_search/routing.py)：任务插入和局部路径优化；
- [`q3.py`](support/solvers/radio_search/q3.py)：最终参数及消融变体。

## 问题四：定向干扰源搜索

定向干扰源的“无信号”可能来自距离过远，也可能来自机器人位于发射方向背面，因此不能直接按全向模型排除圆形区域。

项目采用“中心点 + 8 点内圈 + 12 点外圈”的 21 点布局，并用空间细分证书验证：目标区域内任意位置都能被若干观测点共同约束。搜索过程中同时维护位置可行域和方向状态，在进入外圈阶段后，根据当前已发现源的位置与清除收益重新排列剩余扫描点。

主要实现：

- [`directional_state.py`](support/solvers/radio_search/directional_state.py)：定向观测约束与状态更新；
- [`coverage.py`](support/solvers/radio_search/coverage.py)：覆盖义务与证书账本；
- [`outer_route.py`](support/solvers/radio_search/outer_route.py)：外圈扫描顺序重排；
- [`q4.py`](support/solvers/radio_search/q4.py)：21 点策略、参数和执行逻辑；
- [`q4_coverage_certificate.json`](support/certificates/q4/q4_coverage_certificate.json)：机器可检验的覆盖证书。

证书在 1800 m 目标圆盘、1000 m 保证接收半径下通过精确整数距离、凸性、矩形包含和完整空间细分检查，共认证 5,916 个网格块、15,093 个搜索树节点。

## 结果

在相同场景、相同源配置下配对比较，每组均为 200 例且全部完成。单位为秒/源；节省量为基线减去候选方法，胜/平/负表示候选方法比基线更快/相同/更慢的案例数。

| 问题 | 归档评估集 | 候选策略 | 基线 | 候选 | 配对节省 | 95% 配对 bootstrap CI | 胜/平/负 |
|---|---|---|---:|---:|---:|---|---|
| Q3 | holdout200 | `release` | 241.54 | **233.63** | **7.92** | [6.24, 9.56] | 144/0/56 |
| Q4 | holdout_200 | `release` | 462.01 | 459.40 | 2.60 | [1.46, 3.84] | 149/1/50 |
| Q4 | holdout_200 | `phase_route` | 462.01 | **457.79** | **4.22** | [2.48, 6.02] | 152/1/47 |

Q4 的 `phase_route` 在 `release` 基础上增加外圈路线重排；它相对 `release` 另节省 1.62 秒/源，未校正 95% 区间为 [0.32, 2.98]。策略名保留归档原名，避免把不同实验版本混为一谈。

**开发记录与评估记录分开保存，但当前材料不足以确认所有参数均在查看评估结果前冻结。** Q3 的 `old200` 是旧案例/回归记录；Q4 另有 24 个开发场景的候选比较。表中采用归档名称含 `holdout` 的 200 例结果，这些场景也用于后续消融或敏感性分析，因而不宣称是从未参与模型选择的最终测试集。

区间由同场景差值进行 10,000 次配对 bootstrap 得到，均未做多重比较或策略选择校正。结果支持这些归档场景上的平均耗时改善，不能直接推广为对任意环境的性能保证。

| 其他结果 | 数值 | 来源说明 |
|---|---:|---|
| Q1 两组几何示例直径 | 34.9208 m；48.9413 m | `examples/` 中两组输入 |
| Q3 三组正式测试平均耗时 | 237.71 s/源 | 比赛期间汇总值；原始日志缺失，不可复算 |
| Q4 三组正式测试平均耗时 | 475.57 s/源 | 比赛期间汇总值；原始日志缺失，不可复算 |

配对结果与数据来源见 [`paired_comparison.csv`](support/results/paired_comparison.csv) 和[数据说明](support/data/README.md)。Q4 旧版汇总中的 2.956 秒对应另一组 454.76→451.80 的比较，不用于上表。

## 结果图

![问题三方法概览 / Q3 method overview](figures/q3_method_overview.png)

![问题三、四扫描布局 / Q3 and Q4 scan layouts](figures/q34_scan_layouts.png)

- [问题三方法概览](figures/q3_method_overview.pdf)
- [问题三可行域更新](figures/q3_feasible_updates.pdf)
- [问题三反馈重规划](figures/q3_feedback_replanning.pdf)
- [问题三消融实验](figures/q3_ablation_effect.pdf)
- [问题三、四扫描布局](figures/q34_scan_layouts.pdf)
- [问题四定向覆盖](figures/q4_direction_coverage.pdf)
- [按干扰源数量统计的结果](figures/q34_by_source_count.pdf)

## 代码结构

| 路径 | 内容 |
|---|---|
| `support/solvers/radio_locator/` | 问题一几何定位 |
| `support/solvers/robot/geometry/` | 问题二多边形裁剪与覆盖圆 |
| `support/solvers/radio_search/` | 问题三、四在线搜索策略 |
| `support/experiments/` | 本地模拟器、消融实验和批量分析 |
| `support/certificates/` | 问题四覆盖布局与证书 |
| `support/data/` | 本地实验记录和统计结果 |
| `figures/` | 已导出的结果图 |
| `support/AI工具使用详情.md` | AI 使用说明（依据原项目披露整理） |

[阅读 AI 使用说明](support/AI工具使用详情.md)。

