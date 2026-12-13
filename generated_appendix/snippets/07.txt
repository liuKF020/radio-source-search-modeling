"""凸几何基础算法；裁剪时保留向外的数值余量。"""
from dataclasses import dataclass
from math import cos, dist, hypot, pi, sin

from ..types import Point


def cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def dot(a,b):
    return a[0]*b[0]+a[1]*b[1]


def clip(poly, nx, ny, bound, margin=1e-8):
    """保留nx*x+ny*y >= bound-margin的半平面；不得用该余量扩大排除区域。"""
    if not poly:
        return ()
    result=[]
    previous=poly[-1]
    pv=nx*previous[0]+ny*previous[1]-bound+margin
    for current in poly:
        cv=nx*current[0]+ny*current[1]-bound+margin
        if (cv>=0)!=(pv>=0):
            t=pv/(pv-cv)
            result.append((previous[0]+t*(current[0]-previous[0]),previous[1]+t*(current[1]-previous[1])))
        if cv>=0:
            result.append(current)
        previous,pv=current,cv
    return tuple(result)


def convex_hull(points):
    points=sorted(set(points))
    if len(points)<=1:
        return tuple(points)
    def chain(sequence):
        out=[]
        for p in sequence:
            while len(out)>1 and cross(out[-2],out[-1],p)<=0:
                out.pop()
            out.append(p)
        return out
    return tuple(chain(points)[:-1]+chain(reversed(points))[:-1])


def project_segment(p,a,b):
    dx,dy=b[0]-a[0],b[1]-a[1]
    length2=dx*dx+dy*dy
    t=max(0.,min(1.,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/length2)) if length2 else 0.
    return a[0]+t*dx,a[1]+t*dy


def disk_polygon(center, radius, count=64, outer=False):
    r=radius/cos(pi/count) if outer else radius
    return tuple((center[0]+r*cos(2*pi*k/count),center[1]+r*sin(2*pi*k/count)) for k in range(count))


@dataclass(frozen=True,order=True)
class Cell:
    x: float
    y: float
    half: float

    @property
    def center(self):
        return self.x,self.y

    @property
    def corners(self):
        h=self.half
        return ((self.x-h,self.y-h),(self.x+h,self.y-h),(self.x+h,self.y+h),(self.x-h,self.y+h))

    def distances(self,p):
        dx,dy=abs(self.x-p[0]),abs(self.y-p[1])
        return hypot(max(0.,dx-self.half),max(0.,dy-self.half)),hypot(dx+self.half,dy+self.half)

    def split(self):
        h=self.half/2
        return tuple(Cell(self.x+dx*h,self.y+dy*h,h) for dx in (-1,1) for dy in (-1,1))


def cover_polygon(poly, centers, radius):
    """按Voronoi分区检验多边形是否包含于等半径圆盘的并集。"""
    if not centers:
        return False
    if any(all(dist(p,q)<=radius for p in poly) for q in centers):
        return True
    if len(centers)>3:
        return False  # 大规模备用点组按整个单元被某一圆盘覆盖进行核验。
    for q in centers:
        part=poly
        for other in centers:
            if other==q:
                continue
            # 点更靠近q的条件为2*(q-other)·p >= |q|²-|other|²。
            part=clip(part,2*(q[0]-other[0]),2*(q[1]-other[1]),dot(q,q)-dot(other,other))
        if any(dist(p,q)>radius for p in part):
            return False
    return True
