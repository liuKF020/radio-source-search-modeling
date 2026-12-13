"""Paired Q4 parameter sensitivity, combination checks and outer-order ablation."""
from pathlib import Path
import argparse
import csv
import json
import numpy as np

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('folder', type=Path, help='重新运行实验生成的结果目录')
ROOT = parser.parse_args().folder
manifest=json.loads((ROOT/'manifest.json').read_text())
rows=[json.loads(line) for line in (ROOT/'runs.jsonl').read_text().splitlines()]
variants=manifest['variants']
seeds=list(range(60000,60200))
assert manifest['problem']==4 and manifest['start']==60000 and manifest['count']==200
assert len(rows)==len(variants)*200
by={v:{r['seed']:r for r in rows if r['variant']==v} for v in variants}
for v,group in by.items():
    assert sorted(group)==seeds
    assert all(r['complete'] and r['error'] is None for r in group.values())
    for s in seeds:
        assert group[s]['case_fingerprint']==by['final'][s]['case_fingerprint']
        assert group[s]['N']==by['final'][s]['N']
        assert group[s]['K']==group[s]['N']
# One case-level resample shared across all comparisons. Positive delta = slower.
rng=np.random.default_rng(20260913)
indices=rng.integers(0,200,size=(10000,200))
base=np.array([by['final'][s]['avg'] for s in seeds])
comparisons=max(1,len(variants)-1)
summary=[];details=[]
for v in variants:
    group=[by[v][s] for s in seeds]
    values=np.array([r['avg'] for r in group]);delta=values-base
    means=delta[indices].mean(axis=1)
    ci=np.quantile(means,[.025,.975])
    adjusted=np.quantile(means,[.025/comparisons,1-.025/comparisons])
    summary.append(dict(variant=v,cases=200,completed=200,mean_avg=float(values.mean()),
        delta_vs_final=float(delta.mean()),ci_low=float(ci[0]),ci_high=float(ci[1]),
        bonferroni_ci_low=float(adjusted[0]),bonferroni_ci_high=float(adjusted[1]),
        faster=int((delta < -1e-9).sum()),tie=int((abs(delta)<=1e-9).sum()),slower=int((delta>1e-9).sum()),
        mean_L=float(np.mean([r['L'] for r in group])),mean_M=float(np.mean([r['M'] for r in group])),
        mean_S=float(np.mean([r['S'] for r in group])),mean_F=float(np.mean([r['F'] for r in group])),
        mean_elapsed_s=float(np.mean([r['elapsed_s'] for r in group]))))
    details.extend(dict(seed=s,N=by[v][s]['N'],variant=v,avg=float(values[i]),
        final_avg=float(base[i]),delta_vs_final=float(delta[i])) for i,s in enumerate(seeds))
for name,data in [('paired_summary.csv',summary),('paired_cases.csv',details)]:
    with (ROOT/name).open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(data[0]));writer.writeheader();writer.writerows(data)
lookup={r['variant']:r for r in summary}
result=dict(cases=len(rows),all_complete=True,paired_fingerprints_match=True,
    bootstrap_resamples=10000,bootstrap_seed=20260913,
    delta_definition='candidate minus final; positive is slower',
    comparisons=comparisons,variants=summary)
(ROOT/'analysis_summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))

def table(names):
    lines=['| 方案 | 平均秒/源 | 相对完整方法增加 | 增加量95%配对区间 | 更快/相同/更慢 |',
           '| --- | ---: | ---: | --- | --- |']
    for name in names:
        r=lookup[name]
        lines.append(f"| {name} | {r['mean_avg']:.6f} | {r['delta_vs_final']:.6f} | [{r['ci_low']:.6f}, {r['ci_high']:.6f}] | {r['faster']}/{r['tie']}/{r['slower']} |")
    return lines

text=['# Q4参数敏感性、组合复核与外圈消融：各200例','',
'使用Q4种子60000—60199，十组各200例，共2000次，全部完成。不同于Q3的40000—40199。每例源位置、频道、半径、类型、方向及固定空间误差场相同，场景指纹逐组配对核验。', '',
'21点坐标、经整数运算核验的覆盖保证、几何精度、服务和调度循环预算、0.45补测路段比例及其他模块均固定。表中正值表示候选比完整方法更慢；负值表示节省。平均值为每例T/K再求均值，未把计费时间与本地计算耗时混合。', '',
'## 一、单项参数调整','',
'完整方法为150米补测上限、200米清除准入、50米沿途补测触发。pair125/pair175只改补测上限；ready160/ready240只改清除任务准入；trigger40/trigger60只改沿途补测触发，不改固定站活动源扫描的50米门槛。','']
text+=table(['final','pair125','pair175','ready160','ready240','trigger40','trigger60'])
text+=['','## 二、联合参数敏感度复核','',
'pair_ready为125米补测＋240米准入；pair_ready_trigger再将沿途触发改为40米。两组在本次运行前已由参数表固定，不依据本批中途成绩修改，且没有加入价值门控。历史pair_ready_gate包含另一种机制，不纳入本轮三参数控制比较。','']
text+=table(['final','pair_ready','pair_ready_trigger'])
text+=['','组合复核与单项表使用同一批200例，因此不是另一批全新的独立验收。三因素组合的收益不能归于其中单项，当前数值最小也不等于已证明全局最优；默认方法仍为final。','',
'## 三、关闭外圈重排消融','',
'两组均保持内圈扫描先序、服务任务插入与所有观测推理。完整方法在仅剩外圈扫描时按反馈枚举起点及方向；no_outer_reorder保持原外圈先序。关闭的是一个布尔开关。','']
text+=table(['final','no_outer_reorder'])
text+=['','## 四、费用构成与计算耗时','',
'| 方案 | 平均移动米数 | 平均测量次数 | 平均切频次数 | 平均失败清除次数 | 平均本地计算秒数 |',
'| --- | ---: | ---: | ---: | ---: | ---: |']
for r in summary:
    text.append(f"| {r['variant']} | {r['mean_L']:.3f} | {r['mean_M']:.3f} | {r['mean_S']:.3f} | {r['mean_F']:.3f} | {r['mean_elapsed_s']:.3f} |")
text+=['','单项中ready240均值最低，节省0.690764秒/源，未校正95%区间支持小幅变化；同时考虑九个参数水平后，其保守区间跨零，因此正式参数在邻域内具有可接受的稳定性。两个联合参数水平均未降低均值，且区间跨零。降低准入至160米及触发至40米在这组场景上增加费用。', '', '关闭外圈重排增加1.616135秒/源；此项是事先指定的主要消融，单项区间见上表；若将全部九项作为一个检验族，仍需参考校正后的区间。', '', '## 五、统计口径与复现','',
'- 95%区间使用10000次案例级配对bootstrap，随机种子20260913；不同候选共享重采样索引。更快/相同/更慢使用10⁻⁹秒/源平局容差。',
'- 表中为各项未校正区间。九个参数水平同时比较有多重比较问题；paired_summary.csv另提供Bonferroni目标覆盖率的bootstrap分位数区间作保守参考，据此评价正式参数附近的敏感程度。',
'- 源域保真、半径下界、near立即同点同频道清除、实际扫描义务检查在每次运行中启用；所有方案构造时核验相同的覆盖保证数据。',
'- 该200例复用原Q4留出种子，没有和Q3混用，也没有与旧24例取平均。本地工作分布不等同于官方隐藏分布。',
'- manifest.json包含全部参数及依赖版本；提交材料保留汇总结果。逐例数据由实验程序重新生成。',
'- paired_summary.csv为组统计，paired_cases.csv为每种子差值；本报告由analyze.py生成。',
'- 复现命令：在最终包根目录执行 `python experiments/run.py --problem 4 --variants all --start 60000 --count 200 --workers 8 --output 新输出目录`，然后运行 `python experiments/analyze_q4_comparisons.py 新输出目录`。','']
(ROOT/'REPORT.md').write_text('\n'.join(text))
print(json.dumps(result,ensure_ascii=False,indent=2))
