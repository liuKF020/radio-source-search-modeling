from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Circle, Arc
from matplotlib.lines import Line2D
ROOT=Path(__file__).resolve().parents[1]
from common import chinese_font
font = chinese_font()
plt.rcParams.update({'font.family':font, 'font.size':16,'mathtext.fontset':'dejavusans','axes.unicode_minus':False,'pdf.fonttype':3,'text.usetex':False})
fig,ax=plt.subplots(figsize=(6.9,6.1),layout='constrained')
a=np.arange(6)*np.pi/3
sites=np.vstack(([0.,0.],np.c_[1150*np.cos(a),1150*np.sin(a)]))
for p in sites:
 ax.add_patch(Circle(p,1000,facecolor='#3684b9',edgecolor='#3684b9',alpha=.11,lw=1.2))
ax.add_patch(Circle((0,0),1800,fill=False,edgecolor='#28343c',lw=1.8))
ax.add_patch(Circle((0,0),1150,fill=False,edgecolor='#83939c',lw=1,linestyle='--'))
ax.scatter(sites[:,0],sites[:,1],s=38,color='#145c89',zorder=5)
for i,(x,y) in enumerate(sites):
 ax.annotate(f'$s_{i}$',(x,y),xytext=(-18,-19) if i in [0,1] else (7,6),textcoords='offset points',fontsize=15)
g=1800*np.array([np.cos(np.pi/6),np.sin(np.pi/6)])
ax.plot([0,g[0]],[0,g[1]],color='#a15521',lw=1.3,ls='--')
ax.plot([0,1150],[0,0],color='#6a777f',lw=1.2)
ax.plot([1150,g[0]],[0,g[1]],color='#c06a28',lw=2.1)
ax.scatter(*g,s=40,color='#c06a28',zorder=6)
ax.annotate('$g_*$',g,xytext=(8,3),textcoords='offset points',fontsize=15)
ax.add_patch(Arc((0,0),950,950,theta1=0,theta2=30,color='#a15521',lw=1.4))
ax.text(560,95,r'$30^\circ$',fontsize=14,color='#85441b')
ax.annotate(r'$d_{\max}\approx988.51\,\mathrm{m}$',xy=(g+sites[1])/2,xytext=(1650,-600),ha='center',fontsize=15,color='#85441b',arrowprops={'arrowstyle':'-','color':'#a15521','connectionstyle':'angle3,angleA=90,angleB=0'},bbox={'facecolor':'white','edgecolor':'none','pad':2})
ax.set(xlim=(-2350,2450),ylim=(-2150,2200),aspect='equal',xlabel='$x$ / m',ylabel='$y$ / m')
ax.set_xticks([-2000,-1000,0,1000,2000]);ax.set_yticks([-2000,-1000,0,1000,2000]);ax.tick_params(labelsize=14)
ax.spines[['top','right']].set_visible(False)
legend=[Line2D([0],[0],color='#28343c',lw=1.8,label='源域边界（半径1800 m）'),Line2D([0],[0],color='#3684b9',lw=5,alpha=.4,label='单点覆盖圆盘（半径1000 m）'),Line2D([0],[0],color='#83939c',lw=1,ls='--',label='检测点所在圆周（半径1150 m）')]
ax.legend(handles=legend,loc='upper center',bbox_to_anchor=(.5,-.14),frameon=False,fontsize=15,ncol=1)
fig.savefig(ROOT/'results/figures/q3_coverage_geometry.pdf')
fig.savefig(ROOT/'results/figures/q3_coverage_geometry.png',dpi=160)
