"""第四问定向观测约束、可行域更新与光学清除服务。"""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
from shapely.geometry import Point, Polygon
from shapely.errors import GEOSException
from .core import FeasibleRegionPolicy

@dataclass(frozen=True)
class DirectionalSettings:
    pair_distance_m: float = 150.
    pair_fraction: float = .45
    ready_radius_m: float = 120.
    fixed_active_radius_m: float = 50.
    inset: bool = False
    smart_service: bool = False
    skip_unreachable_active: bool = False
    service_limit: int = 120
    pair_trigger_m: float = 50.
    adaptive_negatives: bool = False
    negative_candidate_limit: int = 12
    radius_refresh_m: float = 15.
    convex_visibility: bool = False
    shadow_checks_per_update: int = 96

class DirectionalPolicy(FeasibleRegionPolicy):
    def __init__(self,problem,measure,clear,*,sites_override=None,observer=None,config=None):
        self.config=config or directional_settings()
        mode='ordered_neg_active'
        if self.config.inset:mode+='_inset'
        super().__init__(problem,measure,clear,'q4_21' if problem==4 else 'q3_7',mode,
                         self.config.ready_radius_m,self.config.fixed_active_radius_m,
                         sites_override=sites_override,observer=observer)
        self.metrics={'skipped_active':0,'adaptive_pair_points':0,'optical_skipped_measures':0,'neighborhood_trials':0,'neighborhood_success':0,'neg_refreshes':0,'neg_area_removed_m2':0.}
        self.shadow_applied={c:set() for c in range(1,21)}
        self.metrics['shadow_checks']=0
        self.metrics['shadow_area_removed_m2']=0.
        self.neg_last={}
        self.radius_lower={c:1000. for c in range(1,21)}
        self.metrics['geometry_fallbacks']=0
        self.geometry_fallback_events=[]
    def optional_tighten(self,c,stage,operation):
        # 附加几何推断失败时，保留已经接纳的实际观测约束，
        # 仅撤回本次附加推断产生的区域与缓存改动。
        old=self.P[c];cached=self.rep.get(c);metrics=self.metrics.copy()
        previous=self.neg_last.get(c);lower=self.radius_lower[c]
        applied=self.shadow_applied[c].copy()
        try:
            operation(c)
        except GEOSException as exc:
            self.P[c]=old
            self.rep.pop(c,None)
            if cached is not None:self.rep[c]=cached
            self.radius_lower[c]=lower
            self.shadow_applied[c]=applied
            if previous is None:self.neg_last.pop(c,None)
            else:self.neg_last[c]=previous
            self.metrics=metrics
            self.metrics['geometry_fallbacks']+=1
            self.geometry_fallback_events.append(dict(action_index=self.actions,
                channel=c,stage=stage,error=repr(exc)))
            # 不通过缓冲、吸附或修补操作伪造可行域和观测证据。
    def observe(self,action,q,channel,result):
        if self.config.convex_visibility and channel in self.active:
            self.optional_tighten(channel,'convex_visibility',self.tighten_visibility)
        if self.config.adaptive_negatives and channel in self.active:
            self.optional_tighten(channel,'adaptive_negatives',self.tighten_negatives)
        return super().observe(action,q,channel,result)
    def tighten_visibility(self,c):
        # 两次有信号与一次无信号联合形成锥形排除区，避免把背向无信号误判为距离过远。
        from itertools import combinations
        from shapely.ops import unary_union
        from .visibility import negative_shadow
        budget=self.config.shadow_checks_per_update;pieces=[]
        for i,j in combinations(range(len(self.posobs[c])),2):
            for k,n in enumerate(self.negobs[c]):
                key=(i,j,k)
                if key in self.shadow_applied[c]:continue
                # 同一观测组合只使用一次，并限制每轮处理数量以控制几何计算开销。
                self.shadow_applied[c].add(key);budget-=1
                poly=negative_shadow(self.posobs[c][i],self.posobs[c][j],n)
                self.metrics['shadow_checks']+=1
                if poly is not None and poly.intersects(self.P[c]):pieces.append(poly)
                if budget<=0:break
            if budget<=0:break
        if pieces:
            old=self.P[c];new=old.difference(unary_union(pieces))
            self.metrics['shadow_area_removed_m2']+=max(0.,old.area-new.area)
            self.update_poly(c,new)
    def tighten_negatives(self,c):
        from itertools import combinations
        from shapely.ops import unary_union
        if len(self.negobs[c])<3:return
        poly=self.P[c]
        # 对可行源g和正观测点s，有R >= |s-g| >= dist(s,P)。
        lower=max([1000.]+[poly.distance(Point(s))-.001 for s in self.posobs[c]])
        lower=min(1500.,max(self.radius_lower[c],lower));self.radius_lower[c]=lower
        key=(len(self.negobs[c]),len(self.posobs[c]))
        previous=self.neg_last.get(c)
        if previous is not None and previous[0]==key and lower-previous[1]<self.config.radius_refresh_m:return
        self.neg_last[c]=(key,lower)
        candidates=[];seen=set()
        for q in self.negobs[c]:
            k=tuple(float(x) for x in q)
            if k in seen:continue
            seen.add(k);d=poly.distance(Point(q))
            if d<lower:candidates.append((d,q))
        candidates.sort(key=lambda a:a[0]);points=[q for d,q in candidates[:self.config.negative_candidate_limit]]
        if len(points)<3:return
        disks=[Point(q).buffer(lower-.002,quad_segs=32) for q in points]
        # 三个无信号点的凸包与接收下界圆盘相交，得到任意发射方向均矛盾的源位置。
        pieces=[]
        for ids in combinations(range(len(points)),3):
            if max(np.linalg.norm(points[i]-points[j]) for i,j in combinations(ids,2))>2*lower:continue
            reg=Polygon([points[i] for i in ids])
            if not reg.is_valid or reg.area<1e-8:continue
            reg=reg.intersection(poly)
            if reg.is_empty:continue
            for i in ids:
                reg=reg.intersection(disks[i])
                if reg.is_empty:break
            if not reg.is_empty:pieces.append(reg)
        if pieces:
            updated=poly.difference(unary_union(pieces))
            self.metrics['neg_area_removed_m2']+=max(0.,poly.area-updated.area)
            self.update_poly(c,updated)
        self.metrics['neg_refreshes']+=1
    def scan_site(self,i):
        q=self.sites[i];unknown=[c for c in range(1,21) if c not in self.found]
        if len(self.found)==16:unknown=[]
        active=[c for c in sorted(self.active) if self.target_rep(c)[1]>self.scan_radius]
        if self.config.skip_unreachable_active:
            keep=[]
            for c in active:
                if self.P[c].distance(Point(q))>1500.000001:self.metrics['skipped_active']+=1
                else:keep.append(c)
            active=keep
        toscan=unknown+active
        if self.receiver in toscan:toscan=[self.receiver]+[c for c in toscan if c!=self.receiver]
        heard=[]
        for c in toscan:
            if c in self.cleared or (len(self.found)==16 and c not in self.found):continue
            if self.measure(q,c,site=i)=='direction':heard.append(c)
        self.fullscan_positions.append(q.copy());self.pending.discard(i)
        todo=[c for c in heard if c in self.active and self.target_rep(c)[1]>self.config.pair_trigger_m]
        if todo and self.pending and self.config.pair_distance_m>0:
            nxt=next(j for j in self.fixed_order if j in self.pending)
            vec=self.sites[nxt]-q;dd=float(np.linalg.norm(vec))
            length=min(self.config.pair_distance_m,dd*self.config.pair_fraction)
            aux=q+vec/dd*length
            for c in todo:
                if c in self.active:self.measure(aux,c)
    def service(self,c):
        if not self.config.smart_service:return super().service(c)
        # 沿用当前代表点；仅在残余区域较小、后续光学移动较短时
        # 跳过一次无线电补测。near反馈仍立即触发同点清除。
        for attempt in range(self.config.service_limit):
            q,r=self.target_rep(c)
            if self.config.inset and r<19.99:
                v=self.pos-q;d=np.linalg.norm(v)
                if d>1e-10:q=q+v/d*min(19.99-r,d)
            if self.clear(q,c)=='success':self.post_clear();return
            q2,r2=self.target_rep(c)
            move=np.linalg.norm(q2-self.pos)
            if r2<=40 and move<=60 and attempt%3!=2:
                # 残余区域较小时连续尝试短距离光学清除，但每第三次仍进行无线电补测。
                self.metrics['optical_skipped_measures']+=1;continue
            self.measure(q,c)
            if c in self.cleared:self.post_clear();return
        raise RuntimeError('service limit')


def directional_settings() -> DirectionalSettings:
    """独立验证前已固定的定向源参数；开发样本种子为10000至10031。"""
    return DirectionalSettings(
        pair_distance_m=150., pair_fraction=.45,
        ready_radius_m=200., fixed_active_radius_m=50.,
        inset=True, smart_service=True, skip_unreachable_active=True,
        service_limit=120, pair_trigger_m=50.,
        adaptive_negatives=True, negative_candidate_limit=12,
        radius_refresh_m=15., convex_visibility=True, shadow_checks_per_update=96)
