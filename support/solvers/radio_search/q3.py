"""第三问正式采用的搜索策略。"""
from dataclasses import replace
from .strategy import StrategySettings, OmnidirectionalSearchPolicy

FINAL_Q3 = StrategySettings(scan_pair=True, pair_step=300.0, belief=True,
                        gate=True, deform=True, layout="q3r_6_1150")

Q3_ABLATIONS = {
    "final": FINAL_Q3,
    "no_pair": replace(FINAL_Q3, scan_pair=False),
    "no_deform": replace(FINAL_Q3, deform=False),
    "no_pair_no_deform": replace(FINAL_Q3, scan_pair=False, deform=False),
}

def build_q3(measure, clear, observer=None, *, ablation="final"):
    """构造论文正式方法及其对应的正式测试策略。"""
    return OmnidirectionalSearchPolicy(measure, clear, Q3_ABLATIONS[ablation], observer)


# 仅为已归档的参数比较程序保留兼容名称。
build_q3_original = build_q3
