# 支撑材料说明

本目录收录论文所用的核心程序、局部仿真实验、归档结果与覆盖证书。当前版本是面向公开仓库的整理副本，只描述实际保留下来的文件。

## 目录

| 路径 | 内容 |
|---|---|
| `solvers/` | 问题一、二的区域定位算法，以及问题三、四的搜索策略实现 |
| `experiments/` | 本地模拟器、批量运行入口与消融/参数分析脚本 |
| `data/` | 问题三、四的部分 JSONL 原始记录和 CSV/JSON 汇总 |
| `results/` | 附录摘录、问题二图表和问题三、四汇总结果 |
| `certificates/q4/` | 21 点扫描布局和覆盖证书 |
| `plots/` | 论文图形生成脚本 |
| `scripts/` | 论文统计、资源生成和证书验证脚本 |
| `run_q3.sh`, `run_q4.sh` | 比赛客户端的 Bash 启动入口；需传入机器人编号并连接相应模拟器 |
| `AI工具使用详情.md/.pdf` | 生成式 AI 使用披露 |

## 环境

```bash
python -m pip install -r requirements.txt
```

固定依赖版本见 `requirements.txt`。部分只涉及数值运算的脚本可不依赖 Shapely，但完整求解器与几何实验应安装全部依赖。

## 推荐检查

从仓库根目录执行：

```bash
python support/scripts/verify_q4_certificate.py
python support/solvers/q2_feedback_bounds.py --grid-steps 200 --search-angle-step 5 --verify-angle-step 2
```

第一个命令对问题四覆盖证书进行确定性复核；第二个命令是问题二求解器的低分辨率冒烟测试，不等同于论文中的完整精度计算。

## 归档边界

比赛官方模拟器不在本仓库中。正式运行的原始 `.jlog`、旧清单中提到的部分问题一输入文件也未随当前 Overleaf 导出保留，因此无法重放服务器交互。`data/` 与 `results/` 保存的是目前实际可用的本地实验数据和汇总材料；引用正式成绩时请以论文中的汇总数字为准。

