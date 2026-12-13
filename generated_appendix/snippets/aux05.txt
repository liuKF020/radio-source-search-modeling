"""Summarize the four paired Q3 ablations; accept an experiment result directory."""
from pathlib import Path
import argparse
import csv
import json
import numpy as np

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('folder', type=Path, help='重新运行实验生成的结果目录')
ROOT = parser.parse_args().folder
rows = [json.loads(line) for line in (ROOT/'runs.jsonl').read_text().splitlines()]
variants = ['final','no_pair','no_deform','no_pair_no_deform']
by_variant = {v: {r['seed']:r for r in rows if r['variant']==v} for v in variants}
seeds = list(range(40000,40200))
assert len(rows)==800
for variant, group in by_variant.items():
    assert sorted(group)==seeds
    assert all(r['complete'] and r['error'] is None for r in group.values())
    assert all(group[s]['case_fingerprint']==by_variant['final'][s]['case_fingerprint'] for s in seeds)
rng = np.random.default_rng(20260913)
indices = rng.integers(0,200,size=(10000,200))
base = np.array([by_variant['final'][s]['avg'] for s in seeds])
summary=[]
for variant in variants:
    group=[by_variant[variant][s] for s in seeds]
    values=np.array([r['avg'] for r in group])
    delta=values-base
    ci=np.quantile(delta[indices].mean(axis=1),[.025,.975])
    summary.append(dict(variant=variant,cases=200,completed=200,
        mean_avg=float(values.mean()),mean_T=float(np.mean([r['T'] for r in group])),
        mean_L=float(np.mean([r['L'] for r in group])),
        mean_M=float(np.mean([r['M'] for r in group])),
        mean_S=float(np.mean([r['S'] for r in group])),
        mean_F=float(np.mean([r['F'] for r in group])),
        mean_elapsed_s=float(np.mean([r['elapsed_s'] for r in group])),
        delta_vs_final=float(delta.mean()),ci_low=float(ci[0]),ci_high=float(ci[1]),
        faster=int((delta < -1e-9).sum()),tie=int((abs(delta)<=1e-9).sum()),slower=int((delta > 1e-9).sum())))
with (ROOT/'paired_summary.csv').open('w') as f:
    writer=csv.DictWriter(f,fieldnames=list(summary[0]));writer.writeheader();writer.writerows(summary)
# Positive contrast: deformation saves more when along-route measurements are enabled.
interaction=np.array([(by_variant['no_deform'][s]['avg']-by_variant['final'][s]['avg'])-
                      (by_variant['no_pair_no_deform'][s]['avg']-by_variant['no_pair'][s]['avg']) for s in seeds])
result=dict(cases=800,all_complete=True,paired_fingerprints_match=True,
    bootstrap_resamples=10000,bootstrap_seed=20260913,delta_definition='ablation minus final; positive means ablation slower',
    variants=summary,interaction=dict(mean=float(interaction.mean()),
    ci95=np.quantile(interaction[indices].mean(axis=1),[.025,.975]).tolist()))
(ROOT/'analysis_summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
labels={'final':'完整方法','no_pair':'关闭沿途补测','no_deform':'关闭扫描点形变','no_pair_no_deform':'两项均关闭'}
text=['# Q3四组消融：统一200例配对评测','',
'种子40000—40199，每组200例，共800次，全部完成。四组逐例源配置指纹相同；七点布局、软代表点、频道筛选、混合路线及单源服务保持一致。',
'', '## 主结果','',
'| 方法 | 完成 | 平均秒/源 | 相对完整方法增加 | 增加量95%配对区间 | 更快/相同/更慢 |',
'| --- | --- | ---: | ---: | --- | --- |']
for r in summary:
    text.append(f"| {labels[r['variant']]} | 200/200 | {r['mean_avg']:.6f} | {r['delta_vs_final']:.6f} | [{r['ci_low']:.6f}, {r['ci_high']:.6f}] | {r['faster']}/{r['tie']}/{r['slower']} |")
text += ['', '正值表示消融后变慢；均值先对每例计算T/K，再对200例取算术平均。区间来自10000次案例级配对bootstrap，四组共用相同重采样索引。更快/相同/更慢按相对完整方法的逐例差统计，平局容差为10⁻⁹秒/源。', '', '## 费用构成','',
'| 方法 | 平均移动米数 | 平均测量次数 | 平均切频次数 | 平均失败清除次数 | 平均本地计算秒数 |',
'| --- | ---: | ---: | ---: | ---: | ---: |']
for r in summary:
    text.append(f"| {labels[r['variant']]} | {r['mean_L']:.3f} | {r['mean_M']:.3f} | {r['mean_S']:.3f} | {r['mean_F']:.3f} | {r['mean_elapsed_s']:.3f} |")
x=result['interaction']
text += ['', '## 模块交互','',
'定义交互量为“有沿途补测时关闭形变的时间增加”减去“无沿途补测时关闭形变的时间增加”。',
f"均值{x['mean']:.6f}秒/源，95%配对区间[{x['ci95'][0]:.6f}, {x['ci95'][1]:.6f}]。正值表示形变在有沿途补测时收益更大；是否稳定需结合区间是否跨零判断，不能简单相加各模块贡献。", '',
'## 消融边界与文件','',
'- no_pair仅取消整站扫描后的沿途补测，保留清除点补测和服务内接近测量。',
'- no_deform仅取消扫描点形变，保留清除位置替代扫描与冗余点删除。',
'- 本次复用原主方法的200例留出种子，不是另抽一批新的独立案例；先前24例属于开发验证。本次结果不与24例均值混合。',
'- 本地工作分布和计费规则见../../README.md，不是官方模拟器成绩。',
'- manifest.json记录参数和运行环境；提交材料保留汇总结果。逐例数据由实验程序重新生成。',
'- paired_summary.csv和analysis_summary.json为配对统计；本文件由对应的实验统计程序生成。', '',
'复现：在最终包根目录使用 `python experiments/run.py --problem 3 --start 40000 --count 200 --workers 4 --output 新输出目录`，再运行 `python experiments/analyze_q3_ablation.py 新输出目录`。', '']
(ROOT/'REPORT.md').write_text('\n'.join(text))
print(json.dumps(result,ensure_ascii=False,indent=2))
