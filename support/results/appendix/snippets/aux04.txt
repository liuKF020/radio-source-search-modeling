"""Produce readable final summaries, without copying action logs into results/."""
from pathlib import Path
import argparse,csv,json
import numpy as np

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('run_dir',type=Path);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();manifest=json.loads((a.run_dir/'manifest.json').read_text())
    records=[json.loads(line) for line in (a.run_dir/'runs.jsonl').read_text().splitlines()]
    variants=manifest['variants'];expected=set(range(manifest['start'],manifest['start']+manifest['count']))
    groups={v:{r['seed']:r for r in records if r['variant']==v} for v in variants}
    if len(records)!=len(variants)*len(expected):raise ValueError('记录数不完整或重复')
    for g in groups.values():
        if set(g)!=expected or not all(r['complete'] and r.get('error') is None for r in g.values()):raise ValueError('存在缺失或未完成案例，不生成完整成绩表')
    baseline='final' if 'final' in groups else variants[0];seeds=sorted(expected)
    for g in groups.values():
        if any(g[s]['case_fingerprint']!=groups[baseline][s]['case_fingerprint'] for s in seeds):raise ValueError('场景不配对')
    indices=np.random.default_rng(20260913).integers(0,len(seeds),size=(10000,len(seeds)))
    base=np.array([groups[baseline][s]['avg'] for s in seeds]);out=[]
    for v in variants:
        g=groups[v];values=np.array([g[s]['avg'] for s in seeds]);delta=values-base;boot=delta[indices].mean(axis=1)
        lo,hi=np.quantile(boot,[.025,.975]);m=max(1,len(variants)-1);cl,ch=np.quantile(boot,[.025/m,1-.025/m])
        out.append({'方案编号':v,'案例数':len(seeds),'完成数':len(seeds),'平均时间_秒每源':float(values.mean()),'相对基线增量_秒每源':float(delta.mean()),'配对95区间下限':float(lo),'配对95区间上限':float(hi),'多项校正区间下限':float(cl),'多项校正区间上限':float(ch)})
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(out[0]));w.writeheader();w.writerows(out)
    print(f'已生成 {len(out)} 行汇总：{a.output}')
if __name__=='__main__':main()
