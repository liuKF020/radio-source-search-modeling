from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Patch
ROOT=Path(__file__).resolve().parents[1]
from common import chinese_font
font = chinese_font()
plt.rcParams.update({'font.family':font,'font.size':17,'axes.unicode_minus':False,'pdf.fonttype':3,'text.usetex':False})
fig,axs=plt.subplots(1,3,figsize=(10,4.2),layout='constrained')
for i,ax in enumerate(axs):
 if i<2:
  x=np.linspace(920,1280,701);y=np.linspace(-120,120,501);X,Y=np.meshgrid(x,y);prior=((X-1100)/150)**2+(Y/85)**2<=1
 else:
  x=np.linspace(-65,65,701);y=np.linspace(-130/3,130/3,501);X,Y=np.meshgrid(x,y);prior=(X/46)**2+(Y/33)**2<=1
 if i==0:
  keep=np.abs(np.arctan2(Y,X))<=np.radians(1.0051)
  for sign in [-1,1]:ax.plot(x,sign*x*np.tan(np.radians(1.0051)),color='#315f85',lw=1.5)
  ax.set_title('(a) 有信号',fontsize=17,pad=28)
  ax.text(.5,1.01,'检测点 (0, 0)，示向度 0°',transform=ax.transAxes,ha='center',fontsize=13)
 elif i==1:
  keep=(X-100)**2+(Y+100)**2>1000**2
  ax.contour(X,Y,(X-100)**2+(Y+100)**2,levels=[1000**2],colors=['#a7663c'],linewidths=1.5)
  ax.set_title('(b) 无信号',fontsize=17,pad=28)
  ax.text(.5,1.01,'检测点 (100, −100)，半径 1000 m',transform=ax.transAxes,ha='center',fontsize=13)
 else:
  keep=(X-10)**2+Y**2>20**2
  ax.contour(X,Y,(X-10)**2+Y**2,levels=[20**2],colors=['#a7663c'],linewidths=1.5)
  ax.scatter([10],[0],c='#8e4b23',marker='x',s=35,zorder=5)
  ax.set_title('(c) 光学清除失败',fontsize=17,pad=28)
  ax.text(.5,1.01,'清除点 (10, 0)，半径 20 m',transform=ax.transAxes,ha='center',fontsize=13)
 z=np.where(prior,np.where(keep,1,0),np.nan)
 ax.contourf(X,Y,z,levels=[-.5,.5,1.5],colors=['#f1d2be','#aacce1'])
 ax.contour(X,Y,prior.astype(float),levels=[.5],colors=['#4b5258'],linewidths=1.3)
 ax.set(xlim=(x[0],x[-1]),ylim=(y[0],y[-1]),aspect='equal',xlabel='$x$ / m',ylabel='$y$ / m')
 ax.tick_params(labelsize=13);ax.spines[['top','right']].set_visible(False)
fig.legend(handles=[Patch(facecolor='#aacce1',label='更新后保留区域'),Patch(facecolor='#f1d2be',label='本次排除区域'),Patch(facecolor='none',edgecolor='#4b5258',label='更新前可行域边界')],loc='outside lower center',ncol=3,frameon=False,fontsize=15)
fig.savefig(ROOT/'results/figures/q3_feasible_updates.pdf')
fig.savefig(ROOT/'results/figures/q3_feasible_updates.png',dpi=160)
