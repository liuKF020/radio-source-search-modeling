"""Build paper assets from completed archived evaluations; no simulation calls."""
from pathlib import Path
import os
import csv
import hashlib
import json
import math
import statistics

os.environ.setdefault('MPLCONFIGDIR', '/tmp/q34_paper_matplotlib')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve()
PACKAGED = HERE.parents[1].name == 'support'
ROOT = HERE.parents[1] / 'data' if PACKAGED else HERE.parents[2]
WORK = HERE.parents[1] if PACKAGED else ROOT / 'paper_q34_work'
FIG = WORK / 'generated/figures' if PACKAGED else WORK / 'overleaf/figures'
TABLE = WORK / 'generated/tables' if PACKAGED else WORK / 'overleaf/tables'
FIG.mkdir(parents=True, exist_ok=True)
TABLE.mkdir(parents=True, exist_ok=True)
(WORK / 'audit').mkdir(parents=True, exist_ok=True)

def read_runs(path, label):
    rows = [json.loads(x) for x in path.read_text().splitlines() if x.strip()]
    rows = [r for r in rows if r['label'] == label]
    assert len(rows) == 200 and len({r['seed'] for r in rows}) == 200
    assert all(r['complete'] and r['K'] == r['N'] and not r.get('error') for r in rows)
    for r in rows:
        assert abs(r['T'] - (r['L']/5+r['S']+5*r['M']+3*r['F']+5*r['K'])) < 1e-6
    return rows

q3_path = ROOT / 'B_Q3_Q4_v3/experiments/q3_holdout200/runs.jsonl'
q4_path = ROOT / 'B_Q4_Rebuild/experiments/holdout_200/runs.jsonl'
if not q4_path.exists():
    candidates=[]
    for path in (ROOT/'B_Q4_Rebuild/experiments').glob('*/runs.jsonl'):
        rows=[json.loads(x) for x in path.read_text().splitlines() if x.strip()]
        if any(r.get('seed')==60000 and r.get('label')=='phase_route' for r in rows):
            candidates.append(path)
    assert len(candidates)==1, candidates
    q4_path=candidates[0]
q3=read_runs(q3_path,'release')
q3_base=read_runs(q3_path,'baseline')
q4=read_runs(q4_path,'phase_route')
q4_base=read_runs(q4_path,'release')
q4_v2=read_runs(q4_path,'baseline')
for rows,base in ((q3,q3_base),(q4,q4_base),(q4,q4_v2)):
    lookup={r['seed']:r for r in base}
    assert all(r['case_fingerprint']==lookup[r['seed']]['case_fingerprint'] for r in rows)

plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,
                     'axes.spines.top':False,'axes.spines.right':False,
                     'pdf.fonttype':42,'ps.fonttype':42})
blue='#245884'; orange='#b35a29'; green='#39785b'
theta=np.linspace(0,2*np.pi,721)
sites3=np.vstack((np.zeros(2),1150*np.c_[np.cos(np.arange(6)*np.pi/3),np.sin(np.arange(6)*np.pi/3)]))
site_path=(WORK/'geometry/q4_21_coordinates.json' if PACKAGED else ROOT/'B_Q4_Rebuild/geometry/q4_21_coordinates.json')
sites4=np.array([[s['x'],s['y']] for s in json.loads(site_path.read_text())['sites']])
fig,axes=plt.subplots(1,2,figsize=(7.0,3.35))
for ax,sites,title in zip(axes,(sites3,sites4),('(a) Q3: 7 initial scan sites','(b) Q4: 21 certified scan sites')):
    ax.plot(1800*np.cos(theta),1800*np.sin(theta),color='0.35',lw=1.1)
    if len(sites)==7:
        for x,y in sites:
            ax.plot(x+1000*np.cos(theta),y+1000*np.sin(theta),color=blue,alpha=.32,lw=.65)
        ax.scatter(sites[1:,0],sites[1:,1],c=blue,s=22,zorder=4)
    else:
        ax.plot(995*np.cos(theta),995*np.sin(theta),ls=':',color=blue,lw=.8)
        ax.plot(1864*np.cos(theta),1864*np.sin(theta),ls=':',color=orange,lw=.8)
        ax.scatter(sites[1:9,0],sites[1:9,1],c=blue,s=22,zorder=4,label='Inner: 995 m')
        ax.scatter(sites[9:,0],sites[9:,1],c=orange,s=22,zorder=4,label='Outer: 1864 m')
        ax.legend(loc='upper center',bbox_to_anchor=(.5,-.18),ncol=2,frameon=False,fontsize=8)
    ax.scatter([0],[0],c='black',marker='x',s=28,zorder=5)
    ax.set(xlim=(-2200,2200),ylim=(-2200,2200),xlabel='x (m)',ylabel='y (m)',title=title)
    ax.set_aspect('equal');ax.set_xticks([-2000,0,2000]);ax.set_yticks([-2000,0,2000])
fig.tight_layout(w_pad=2)
fig.savefig(FIG/'q34_scan_layouts.pdf',bbox_inches='tight')
plt.close(fig)

fig,axes=plt.subplots(1,2,figsize=(7.0,2.85))
for ax,rows,title,target,color in zip(axes,(q3,q4),('(a) Q3','(b) Q4'),(220,420),(blue,orange)):
    data=[[r['avg'] for r in rows if r['N']==n] for n in range(10,17)]
    boxes=ax.boxplot(data,positions=range(10,17),widths=.55,showfliers=True,patch_artist=True,
                     medianprops={'color':'black','linewidth':1},whiskerprops={'color':'0.4'},capprops={'color':'0.4'},
                     flierprops={'marker':'o','markersize':2.3,'markerfacecolor':'none','markeredgecolor':'0.5'})
    for b in boxes['boxes']:b.set(facecolor=color,alpha=.2,edgecolor=color)
    ax.plot(range(10,17),[statistics.mean(x) for x in data],'o-',color=color,ms=3,lw=1,label='Mean')
    ax.set(xlabel='Number of sources (sample count)',ylabel='Time per source (s)',title=title)
    ax.set_xticks(range(10,17),[f'{n}\n({len(data[n-10])})' for n in range(10,17)],fontsize=8)
    ax.grid(axis='y',alpha=.15);ax.legend(frameon=False,fontsize=8)
fig.tight_layout(w_pad=2)
fig.savefig(FIG/'q34_by_source_count.pdf',bbox_inches='tight');plt.close(fig)

components=[]
for rows in (q3,q4):
    components.append([statistics.mean(r['L']/5/r['N'] for r in rows),
                       statistics.mean((5*r['M']+r['S'])/r['N'] for r in rows),
                       statistics.mean(3*r['F']/r['N'] for r in rows),5.])
data={'evaluations':{},'source_files':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (q3_path,q4_path)},
      'cost_components':{'q3':components[0],'q4':components[1]},
      'note':'All values are local virtual-time evaluations. No official final-test result is synthesized.'}
for name,rows in [('q3',q3),('q4',q4)]:
    data['evaluations'][name]={'n':len(rows),'mean':statistics.mean(r['avg'] for r in rows),
       'wall_mean':statistics.mean(r['cpu_s'] for r in rows),'wall_max':max(r['cpu_s'] for r in rows),
       'by_N':{n:{'n':sum(r['N']==n for r in rows),'mean':statistics.mean(r['avg'] for r in rows if r['N']==n)} for n in range(10,17)}}
    with (WORK/'audit'/f'{name}_paper_cases.csv').open('w',newline='') as out:
        writer=csv.DictWriter(out,fieldnames=['seed','N','K','T','avg','L','M','S','F','cpu_s','case_fingerprint'])
        writer.writeheader();writer.writerows({k:r[k] for k in writer.fieldnames} for r in rows)
(WORK/'audit/paper_statistics.json').write_text(json.dumps(data,indent=2,ensure_ascii=False))
print(json.dumps(data,ensure_ascii=False,indent=2))
