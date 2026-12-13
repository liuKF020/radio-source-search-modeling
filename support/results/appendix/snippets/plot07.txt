from pathlib import Path
import sys,json,itertools
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Ellipse
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'solvers'))
from radio_search.q3 import build_q3
from radio_search.core import open_route
OUT=ROOT/'results/figures'
from common import chinese_font
font = chinese_font()
plt.rcParams.update({'font.family':font,'font.size':16,'pdf.fonttype':3,'axes.unicode_minus':False,'text.usetex':False})
def length(points,order):return float(sum(np.linalg.norm(points[b]-points[a]) for a,b in zip(order[:-1],order[1:])))
def best_moves(points,order):
 moves=[];old=length(points,order)
 for i in range(1,len(order)-1):
  for j in range(i+1,len(order)):
   o=order[:i]+list(reversed(order[i:j+1]))+order[j+1:];moves.append((old-length(points,o),'2opt',o))
 for i in range(1,len(order)):
  o=order[:i]+order[i+1:]
  for j in range(1,len(o)+1):
   v=o[:j]+[order[i]]+o[j:];moves.append((old-length(points,v),'relocate',v))
 return max(moves,key=lambda x:x[0])
examples=[(np.array([[0,0],[400,400],[0,400],[400,0]],float),[0,1,2,3],[0,2,1,3],'2-opt反转'),
          (np.array([[0,0],[400,0],[400,400],[0,400],[200,50]],float),[0,1,2,3,4],[0,4,1,2,3],'单任务移位')]
report={'local':[]}
fig,axs=plt.subplots(2,2,figsize=(9.5,8.0),layout='constrained')
def draw_path(ax,pts,order,names,color):
 for a,b in zip(order[:-1],order[1:]):
  ax.annotate('',xy=pts[b],xytext=pts[a],arrowprops={'arrowstyle':'->','color':color,'lw':1.7,'shrinkA':6,'shrinkB':6})
 ax.scatter(pts[1:,0],pts[1:,1],s=35,color=color,zorder=4)
 ax.scatter(*pts[0],marker='*',s=115,color='#222',zorder=5)
 for p,name in zip(pts,names):ax.annotate(name,p,xytext=(7,8),textcoords='offset points',fontsize=16)
 ax.set_aspect('equal');ax.set_xlabel('');ax.set_ylabel('$y$ / m');ax.spines[['top','right']].set_visible(False);ax.tick_params(labelsize=11)
for row,(pts,before,after,title) in enumerate(examples):
 names=['Q']+list('ABCD')[:len(pts)-1]
 best=best_moves(pts,before);assert abs(best[0]-(length(pts,before)-length(pts,after)))<1e-8
 r=dict(operation=title,points=pts.tolist(),before=before,after=after,before_m=length(pts,before),after_m=length(pts,after),saved_m=best[0],best_move_kind=best[1]);report['local'].append(r)
 for col,o in enumerate([before,after]):
  ax=axs[row,col];draw_path(ax,pts,o,names,'#aa795c' if col==0 else '#286e9d');ax.set_xlim(-70,480);ax.set_ylim(-65,470)
  route=' → '.join(names[i] for i in o)
  ax.set_title(f'({chr(97+row*2+col)}) {title}'+('前' if col==0 else '后'),fontsize=16,pad=12)
  ax.text(.5,-.25,f'{route}\n路长 {length(pts,o):.2f} m',transform=ax.transAxes,ha='center',fontsize=15)
fig.savefig(OUT/'q3_local_route_moves.pdf');fig.savefig(ROOT/'results/figures/q3_local_route_moves.png',dpi=150)
plt.close(fig)
# Feed two legal, rounded zero-noise bearings to the actual final policy.
G=np.array([1050.,20.]);q=np.array([1000.,0.]);history=np.array([1050.,-600.])
def measure(p,c):
 d=G-np.asarray(p);return 'direction',round(float(np.degrees(np.arctan2(d[1],d[0]))%360),2)
pol=build_q3(measure,lambda p,c:'success');pol.measure(history,1);pol.pending={1,2};pol.pos=q.copy()
z0,r0=pol.target_rep(1);tasks0,coords0,oldorder=pol.task_route()
pol.measure(q,1);z1,r1=pol.target_rep(1);tasks1,coords1,neworder=pol.task_route()
assert tasks0==tasks1 and oldorder==[0,2,1] and neworder==[2,0,1] and r1<19.99
pts0=np.vstack([q,coords0]);pts1=np.vstack([q,coords1]);old=[0]+[x+1 for x in oldorder];new=[0]+[x+1 for x in neworder]
# Exhaustive enumeration verifies the best route for each of these three-task states.
for pts,chosen in [(pts0,old),(pts1,new)]:
 assert abs(length(pts,chosen)-min(length(pts,[0]+list(p)) for p in itertools.permutations([1,2,3])))<1e-7
report['dynamic']=dict(current=q.tolist(),true_source_for_measurement_only=G.tolist(),previous_measurement=history.tolist(),previous_bearing=measure(history,1)[1],new_bearing=measure(q,1)[1],representative_before=z0.tolist(),radius_before=float(r0),representative_after=z1.tolist(),radius_after=float(r1),old_order=old,new_order=new,prior_estimated_length=length(pts0,old),retain_old_order_updated_length=length(pts1,old),new_order_updated_length=length(pts1,new),saved_reference_distance=length(pts1,old)-length(pts1,new))
fig,axs=plt.subplots(1,2,figsize=(8.4,5.8),layout='constrained')
for panel,(pts,order) in enumerate([(pts1,old),(pts1,new)]):
 i=panel+1
 ax=axs[panel];names=['Q','$s_1$','$s_2$','$z_c$'];draw_path(ax,pts,order,names,'#aa795c' if i<2 else '#286e9d')
 ax.scatter(pts[1:3,0],pts[1:3,1],s=70,marker='s',facecolors='white',edgecolors='#286e9d',zorder=5)
 ax.set_xlim(450,1310);ax.set_ylim(-140,1110)
 for label in ax.texts:
  if label.get_text()=='Q':label.set_position((-20,-16))
  if label.get_text()=='$z_c$' and i>0:label.set_position((-10,14))
 if i>0:
  inset=ax.inset_axes([.53,.53,.45,.25])
  for a,b in zip(order[:2],order[1:3]):
   inset.annotate('',xy=pts[b],xytext=pts[a],arrowprops={'arrowstyle':'->','color':'#aa795c' if i==1 else '#286e9d','lw':1.4,'shrinkA':4,'shrinkB':4})
  for j,name in [(0,'Q'),(3,'$z_c$'),(1,'$s_1$')]:
   inset.scatter(*pts[j],s=18,color='#286e9d')
   inset.annotate(name,pts[j],xytext=(-6,7),textcoords='offset points',fontsize=10)
  inset.set_xlim(975,1180);inset.set_ylim(-35,65);inset.set_aspect('equal');inset.set_xticks([]);inset.set_yticks([])
  inset.set_title('当前点附近放大',fontsize=10,pad=5)

 title=['观测前的计划','新观测后保留原次序','新观测后重新规划'][i]
 ax.set_title(f'({chr(97+panel)}) {title}',fontsize=16,pad=12)
 ax.set_xticks([600,900,1200]);ax.set_yticks([0,500,1000])
 rad=r0 if i==0 else r1
 ax.text(.5,-.18,f'$r_c={rad:.2f}$ m\n参考路长 {length(pts,order):.2f} m',transform=ax.transAxes,ha='center',fontsize=15)
 # Offset routing decision shown explicitly below the plot.
 ax.text(.5,-.32,'下一任务：'+('扫描 $s_1$' if i<2 else '清除源 $c$'),transform=ax.transAxes,ha='center',fontsize=13,color='#713f27' if i<2 else '#145c89')
fig.savefig(OUT/'q3_feedback_replanning.pdf');fig.savefig(ROOT/'results/figures/q3_feedback_replanning.png',dpi=150)
(ROOT/'results/examples/q3_dynamic_examples.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
