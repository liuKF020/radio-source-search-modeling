"""Reproduce Q3/Q4 result figures directly from the readable CSV summaries."""
import csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from common import ROOT,OUT,chinese_font
plt.rcParams.update({'font.family':chinese_font(),'axes.unicode_minus':False,'pdf.fonttype':3,'font.size':11})
def read(path):return list(csv.DictReader(path.open(encoding='utf-8-sig')))
for q in (3,4):
    rows=read(ROOT/f'results/q{q}/按源数分组.csv')
    x=np.array([int(r['源总数']) for r in rows]);y=np.array([float(r['平均时间_秒每源']) for r in rows])
    lo=np.array([float(r['均值95区间下限']) for r in rows]);hi=np.array([float(r['均值95区间上限']) for r in rows])
    fig,ax=plt.subplots(figsize=(7.6,3.8),layout='constrained')
    ax.errorbar(x,y,yerr=[y-lo,hi-y],color='#286e9d',marker='o',lw=1.8,capsize=4,label='分组均值与95%置信区间')
    for n,v in zip(x,y):ax.annotate(f'{v:.1f}',(n,v),xytext=(7,5),textcoords='offset points',fontsize=10)
    ax.set_xticks(x,[f'{r["源总数"]}\n(n={r["案例数"]})' for r in rows])
    ax.set_xlabel('每个测试场景的干扰源总数 N（括号内为案例数）');ax.set_ylabel('平均每源定位清除时间 / (s/源)')
    ax.grid(axis='y',alpha=.2);ax.spines[['top','right']].set_visible(False);ax.set_xlim(9.7,16.6);ax.legend(frameon=False,fontsize=10)
    fig.savefig(OUT/f'q{q}_time_by_source_count.pdf');fig.savefig(OUT/f'q{q}_time_by_source_count.png',dpi=160);plt.close(fig)
plt.rcParams.update({'font.size':14})
rows=read(ROOT/'results/q3/消融结果.csv')[1:]
fig,ax=plt.subplots(figsize=(8.3,2.8),layout='constrained')
for i,r in enumerate(rows):
    d=float(r['相对完整方法增量_秒每源']);lo=float(r['配对95区间下限']);hi=float(r['配对95区间上限'])
    ax.errorbar(d,i,xerr=[[d-lo],[hi-d]],fmt='o',color='#337a9d',capsize=5,markersize=7)
    ax.text(6.6,i,f"{float(r['平均时间_秒每源']):.3f} 秒/源",va='center',fontsize=13)
ax.set_yticks(range(3),[r['方案'] for r in rows]);ax.set_ylim(2.4,-.4);ax.set_xlim(-.6,9.3);ax.set_xticks([0,2,4,6]);ax.axvline(0,color='gray',ls='--',lw=1)
ax.set_xlabel('较完整方法增加的平均时间 / (秒/源)');ax.spines[['top','right']].set_visible(False);ax.grid(axis='x',alpha=.15)
fig.savefig(OUT/'q3_ablation_effect.pdf');fig.savefig(OUT/'q3_ablation_effect.png',dpi=150)
