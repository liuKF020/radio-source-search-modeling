# 论文绘图

绘图依赖与生成命令如下，工作目录为支撑材料根目录。

```bash
python -m pip install -r plots/requirements.txt
python plots/build_problem1_assets.py
python plots/build_problem1_monte.py
python plots/build_problem2_assets.py
python plots/build_all.py
```

前三条绘图命令生成Q1/Q2的`results/latex/`图形与表格；最后一条生成Q3/Q4的`results/figures/`图片。统计图读取已归档结果，不重新运行大规模实验。Q1/Q2其他几何示意图本身是LaTeX绘图源码，保留在`results/latex/figures/`。

`results/图表索引.csv`记录图表与生成程序的对应关系。环境变量`PAPER_FONT`指定中文字体。`build_all.py`负责Q3/Q4五个脚本、九张图；Q1/Q2采用独立生成入口。
