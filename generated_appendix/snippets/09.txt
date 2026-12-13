"""根据实际观测构造有界的保守可行域外包多边形，并缓存计算结果。"""
from dataclasses import dataclass
from functools import lru_cache
from math import cos, dist, radians, sin

from ..config import SafetyConfig
from ..types import Observation
from .primitives import Cell, clip, cover_polygon


@dataclass(frozen=True)
class HardRegion:
    cells: tuple[Cell,...]
    polygons: tuple[tuple,...]

    @property
    def vertices(self):
        return tuple(sorted({p for poly in self.polygons for p in poly}))

    def verify_cover(self,centers,radius=19.99):
        return bool(self.polygons) and all(cover_polygon(poly,centers,radius) for poly in self.polygons)


def point_possible(g,observations,problem):
    if dist(g,(0.,0.))>1800+1e-8:
        return False
    positives=[o for o in observations if o.result in ('direction','near')]
    lower=max([1000.]+[dist(g,o.action.position) for o in positives])
    if lower>1500+1e-8:
        return False
    for o in observations:
        p=o.action.position
        if o.result=='near' and dist(g,p)>5+1e-8:
            return False
        if o.result=='no_target_in_range' and dist(g,p)<=20:
            return False
        if problem==3 and o.result=='no_signal' and dist(g,p)<=lower:
            return False
        if o.result=='direction':
            low,high=radians(o.bearing_deg-o.halfwidth_deg),radians(o.bearing_deg+o.halfwidth_deg)
            x,y=g[0]-p[0],g[1]-p[1]
            if -sin(low)*x+cos(low)*y < -1e-8 or sin(high)*x-cos(high)*y < -1e-8:
                return False
    return True


@lru_cache(maxsize=192)
def build_region(problem: int, observations: tuple[Observation,...], side: float=20.) -> HardRegion:
    positives=[o for o in observations if o.result in ('direction','near')]
    if not positives:
        return HardRegion((),())  # 尚无观测的频道不在此构造主动清除区域，其发现由覆盖搜索负责。
    pending=[Cell(0.,0.,1800.)]
    kept=[]
    while pending:
        cell=pending.pop()
        if cell.distances((0.,0.))[0]>1800+1e-8:
            continue
        lower=max([1000.]+[cell.distances(o.action.position)[0] for o in positives])
        if lower>1500+1e-8:
            continue
        poly=cell.corners
        possible=True
        for o in observations:
            p=o.action.position
            if o.result=='near' and cell.distances(p)[0]>5+1e-8:
                possible=False; break
            if problem==3 and o.result=='no_signal' and cell.distances(p)[1]<lower-1e-8:
                possible=False; break
            if o.result=='direction':
                lo,hi=radians(o.bearing_deg-o.halfwidth_deg),radians(o.bearing_deg+o.halfwidth_deg)
                for nx,ny in ((-sin(lo),cos(lo)),(sin(hi),-cos(hi))):
                    poly=clip(poly,nx,ny,nx*p[0]+ny*p[1])
            if not poly:
                possible=False; break
        if not possible:
            continue
        if any(o.result=='no_target_in_range' and all(dist(v,o.action.position)<20-1e-8 for v in poly)
               for o in observations):
            continue
        if 2*cell.half>side:
            pending.extend(cell.split())
        else:
            kept.append((cell,poly))
    kept.sort(key=lambda item:item[0])
    return HardRegion(tuple(c for c,p in kept),tuple(p for c,p in kept))


class GeometryEngine:
    def __init__(self,problem: int,safety: SafetyConfig):
        self.problem,self.safety=problem,safety

    def region(self,channel):
        region=build_region(self.problem,channel.observations,self.safety.cell_side_m)
        if channel.status=='active' and not region.cells:
            # 已发现目标的矛盾区域不能解释为该频道不存在目标。
            raise ValueError('active hard region empty: rebuild from raw observations or reconcile protocol')
        return region
