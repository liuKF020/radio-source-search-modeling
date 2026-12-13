"""正式策略共用的位置估计、滚动补测和任务调度。"""
from dataclasses import dataclass, replace
import numpy as np
from shapely.geometry import Point
from shapely.ops import unary_union
from shapely.errors import GEOSException
from .core import FeasibleRegionPolicy, open_route, ring, negdisk, DOMAIN, QUASI
from shapely import contains_xy
from .directional_state import DirectionalPolicy, directional_settings

@dataclass(frozen=True)
class StrategySettings:
    layout: str = 'q3r_6_1150'
    pair: str = 'old'
    deform: bool = False
    gate: bool = False
    belief: bool = False
    ready: float = 200.
    scan_pair: bool = False
    pair_step: float = 150.

class RollingStrategy:
    def observe(self,action,q,c,result):
        if action=='measure':self.public_readings[c,tuple(float(x) for x in q)]=(result['result'],result.get('svd_deg'))
        return super().observe(action,q,c,result)
    def target_rep(self,c):
        cached=c in self.rep
        q,r=super().target_rep(c)
        if cached or not self.search.belief or r<=40 or not self.posobs[c]:return q,r
        poly=self.P[c];vs=np.asarray(poly.convex_hull.exterior.coords)[:-1]
        aa=vs[1:-1]-vs[0];bb=vs[2:]-vs[0]
        area=np.abs(aa[:,0]*bb[:,1]-aa[:,1]*bb[:,0])/2
        if area.sum()<1e-8:return q,r
        # 按凸包三角剖分面积分配Sobol样本，再剔除落在可行域外的候选位置。
        idx=np.searchsorted(np.cumsum(area)/area.sum(),QUASI[:,0],side='right').clip(0,len(area)-1)
        rr=np.sqrt(QUASI[:,1]);tt=QUASI[:,2]
        xy=(1-rr[:,None])*vs[0]+(rr*(1-tt))[:,None]*vs[idx+1]+(rr*tt)[:,None]*vs[idx+2]
        xy=xy[contains_xy(poly,xy[:,0],xy[:,1])][:128]
        if len(xy)<8:return q,r
        pos=np.asarray(self.posobs[c]);neg=np.asarray(self.negobs[c])
        vp=pos[None,:,:]-xy[:,None,:];dp=np.linalg.norm(vp,axis=2)
        lower=np.maximum(1000,dp.max(axis=1));upper=np.full(len(xy),1500.)
        # 正观测限定接收半径下界；全向情况下，无信号观测限定其上界。
        if len(neg):
            vn=neg[None,:,:]-xy[:,None,:];dn=np.linalg.norm(vn,axis=2)
            upper=np.minimum(upper,dn.min(axis=1))
        weights=np.maximum(0,upper-lower)
        if self.problem==4:
            # 工作先验对全向与定向类型赋相同权重，接收半径按均匀分布积分；
            # 定向发射角使用等间隔数值求积。该权重只用于选点，不收缩硬可行域。
            angles=(np.arange(64)+.5)*2*np.pi/64
            directions=np.c_[np.cos(angles),np.sin(angles)]
            valid=(vp@directions.T>=0).all(axis=1)
            high=np.full(valid.shape,1500.)
            if len(neg):high=np.minimum(high,np.where(vn@directions.T>=0,dn[:,:,None],1500.).min(axis=1))
            weights+=np.mean(valid*np.maximum(0,high-lower[:,None]),axis=1)
        if weights.sum()<1e-8:return q,r
        center=np.sum(xy*weights[:,None],axis=0)/weights.sum()
        # 用Weiszfeld迭代近似加权几何中位数，降低预计的欧氏清除移动误差。
        for _ in range(8):
            w=weights/np.maximum(np.linalg.norm(xy-center,axis=1),1e-4)
            center=np.sum(xy*w[:,None],axis=0)/w.sum()
        if not poly.covers(Point(center)):center=xy[np.argmin(np.linalg.norm(xy-center,axis=1))]
        radius=float(np.linalg.norm(vs-center,axis=1).max())
        # 选点采用加权估计，但覆盖半径仍按全部凸包顶点计算，保持保守准入判断。
        self.rep[c]=(center,radius)
        return self.rep[c]

    def scan_site(self,i):
        self.planning_due=True
        if self.problem==3 and self.search.gate:
            q=self.sites[i]
            heard=[]
            unknown=[c for c in range(1,21) if c not in self.found and not self.P[c].is_empty]
            active=[c for c in sorted(self.active) if self.target_rep(c)[1]>50]
            for c in sorted(unknown+active,key=lambda c:c!=self.receiver):
                # 优先测当前频道；可行域与检测点相距超过最大接收距离时跳过该频道。
                if c not in self.found and len(self.found)==16:continue
                if self.P[c].distance(Point(q))>1500.000001:continue
                if self.measure(q,c,site=i)=='direction':heard.append(c)
            self.fullscan_positions.append(q.copy());self.pending.discard(i)
            if self.search.scan_pair and self.pending:
                todo=[c for c in heard if c in self.active and self.target_rep(c)[1]>75]
                if todo:
                    tasks,coords,order=self.task_route()
                    if order:
                        v=coords[order[0]]-q;d=np.linalg.norm(v)
                        if d>100:
                            aux=q+v/d*min(self.search.pair_step,.5*d)
                            # 沿下一任务方向共享补测点，同时受距离上限与路段比例约束。
                            for c in todo:
                                if c in self.active:self.measure(aux,c)
            return
        if self.problem!=4 or self.search.pair=='old':return super().scan_site(i)
        saved=self.config
        self.config=replace(saved,pair_distance_m=0.)
        q=self.sites[i];before=self.obs.copy()
        try:super().scan_site(i)
        finally:self.config=saved
        heard=[c for c in sorted(self.active) if self.obs[c]>before[c] and self.target_rep(c)[1]>self.pair_trigger_radius]
        if not heard or not self.pending:return
        tasks,coords,order=self.task_route()
        if not order:return
        target=coords[order[0]];v=target-q;d=np.linalg.norm(v)
        if d<1e-6:return
        length=min(self.search.pair_step,.45*d)
        # 第四问使用规划后的下一任务确定补测方向，补测步长不超过路段的45%。
        aux=q+v/d*length
        for c in heard:
            if c in self.active:self.measure(aux,c)

    def merge_future_sites(self):
        if self.problem==3 and self.search.deform:
            return self.deform_sites()

    def deform_sites(self):
        unknown=[c for c in range(1,21) if c not in self.found]
        if not unknown or not self.pending:return
        residual=unary_union([self.P[c] for c in unknown])
        tasks,coords,order=self.task_route();best=None
        for place,index in enumerate(order):
            kind,j=tasks[index]
            if kind!='scan':continue
            q=self.sites[j];prev=self.pos if place==0 else coords[order[place-1]]
            nxt=coords[order[place+1]] if place+1<len(order) else prev
            v=nxt-prev;d2=float(v@v)
            desired=prev+v*np.clip((q-prev)@v/max(d2,1e-9),0,1)
            if np.linalg.norm(desired-q)<20:continue
            other=unary_union([self.site_disks[k] for k in self.pending if k!=j])
            required=residual.difference(other)
            # 只需由当前站补足其他站未覆盖的残余区域；二分寻找仍满足覆盖的移动幅度。
            lo=0.;hi=1.
            for _ in range(9):
                mid=(lo+hi)/2;candidate=q+mid*(desired-q)
                if required.difference(negdisk(candidate,1000)).is_empty:lo=mid
                else:hi=mid
            candidate=q+lo*(desired-q)
            gain=np.linalg.norm(q-prev)+np.linalg.norm(q-nxt)-np.linalg.norm(candidate-prev)-np.linalg.norm(candidate-nxt)
            # 覆盖条件通过后再比较路程收益，每次仅接受一个收益超过20米的站点调整。
            if gain>20 and (best is None or gain>best[0]):best=(gain,j,candidate)
        if best:
            _,j,q=best;self.sites[j]=q;self.site_disks[j]=negdisk(q,1000)
            self.search_metrics['merges']+=1

    def task_route(self):
        tasks=[];coords=[]
        for i in sorted(self.pending):
            tasks.append(('scan',i));coords.append(self.sites[i])
        for c in sorted(self.active):
            q,r=self.target_rep(c)
            # 搜索任务尚未结束时按覆盖半径准入清除任务；搜索结束后处理全部已发现源。
            if not self.pending or r<=self.ready_radius:
                tasks.append(('clear',c));coords.append(q)
        if not tasks:return tasks,coords,[]
        return tasks,coords,open_route(self.pos,coords,tries=6,relocate=True)

    def run(self):
        ids=sorted(self.pending)
        self.fixed_order=[ids[j] for j in open_route(self.pos,[self.sites[i] for i in ids],tries=4)]
        self.scan_site(0)
        for _ in range(1500):
            if len(self.found)==16:self.pending.clear()
            if not(self.pending or self.active):break
            try:self.merge_future_sites()
            except GEOSException:self.search_metrics['merge_geometry_errors']+=1
            tasks,coords,order=self.task_route()
            if not order:break
            kind,c=tasks[order[0]]
            # 每轮只执行当前最优路线的首任务，利用新观测重新规划后续任务。
            self.next_anchor=coords[order[1]] if len(order)>1 else None
            if kind=='scan':self.scan_site(c)
            else:self.service(c)
        else:raise RuntimeError('scheduler limit')
        if self.active or self.pending:raise RuntimeError('unfinished tasks')
        if len(self.found)<16:
            for c in range(1,21):
                if c not in self.found and not self.P[c].is_empty and len(self.negative[c])!=len(self.sites):
                    raise RuntimeError('missing coverage')

class OmnidirectionalSearchPolicy(RollingStrategy,FeasibleRegionPolicy):
    def __init__(self,measure,clear,config=StrategySettings(),observer=None):
        self.search=config;self.search_metrics=dict(merges=0,merge_geometry_errors=0)
        self.public_readings={};self.planning_due=False
        mode='mixed_active_radii_route_inset_replace_approach'
        super().__init__(3,measure,clear,config.layout,mode,1e9,observer=observer)
        if not DOMAIN.difference(unary_union(self.site_disks)).is_empty:
            raise ValueError('initial Q3 cover failed conservative polygon certificate')

class DirectionalSearchBase(RollingStrategy,DirectionalPolicy):
    def __init__(self,measure,clear,sites,config=StrategySettings(),observer=None):
        self.search=config;self.search_metrics=dict(merges=0,merge_geometry_errors=0)
        self.public_readings={};self.planning_due=False
        super().__init__(4,measure,clear,sites_override=sites,observer=observer)
        self.ready_radius=config.ready
