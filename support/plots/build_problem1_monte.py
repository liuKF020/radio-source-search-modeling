"""Build Q1 Monte Carlo figure directly from trial counts; no embedded percentages."""
from pathlib import Path
import csv
import json
ROOT=Path(__file__).resolve().parents[1]
report=json.loads((ROOT/'results/q1/monte_carlo/summary.json').read_text())
for g in report['groups']:
    rows=list(csv.DictReader((ROOT/f"results/q1/monte_carlo/n{g['n']}_trials.csv").open()))
    bounded=[r for r in rows if r['status']=='bounded']
    assert len(rows)==g['trials'] and len(bounded)==g['bounded']
    assert sum(r['covered']=='True' for r in bounded)==g['covered']
coordinates=' '.join(f"({g['n']},{g['coverage_percent']:.2f})" for g in report['groups'])
s=r'''% Generated from results/q1/monte_carlo/summary.json
\begin{tikzpicture}
\begin{axis}[width=0.70\linewidth,height=4.8cm,
 xlabel={检测点数 $n$},ylabel={有界试验中的覆盖比例/\%},
 xmin=1.5,xmax=8.5,ymin=89,ymax=101,
 xtick={2,3,4,5,6,7,8},ytick={90,92,94,96,98,100},
 tick label style={font=\footnotesize},label style={font=\small},
 grid=major,grid style={gray!15},
 every node near coord/.append style={font=\scriptsize,yshift=3pt}]
 \addplot[blue!65!black,thick,mark=*,mark size=1.8pt,nodes near coords]
 coordinates {COORDINATES};
\end{axis}
\end{tikzpicture}
'''.replace('COORDINATES',coordinates)
output=ROOT/'results/latex/figures/q1_monte.tex'
output.write_text(s)
print(output)
