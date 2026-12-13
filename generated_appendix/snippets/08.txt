"""具有覆盖保证的清除邻域与有限光学覆盖点组。"""
from functools import lru_cache
from itertools import combinations
from math import atan2, ceil, cos, dist, floor, sin, sqrt
from random import Random

from .hard_region import HardRegion
from .primitives import dot


def diameter_circle(a,b):
    center=((a[0]+b[0])/2,(a[1]+b[1])/2)
    return center,dist(a,b)/2


def circle3(a,b,c):
    d=2*(a[0]*(b[1]-c[1])+b[0]*(c[1]-a[1])+c[0]*(a[1]-b[1]))
    if abs(d)<1e-10:
        circles=[diameter_circle(x,y) for x,y in combinations((a,b,c),2)]
        # 近共线三点在浮点运算下可能不能通过精确的直径圆判定；
        # 因此按候选圆心到最远顶点的实际距离修正半径。
        return min(((q,max(dist(p,q) for p in (a,b,c))) for q,_ in circles),key=lambda item:item[1])
    aa,bb,cc=dot(a,a),dot(b,b),dot(c,c)
    center=((aa*(b[1]-c[1])+bb*(c[1]-a[1])+cc*(a[1]-b[1]))/d,
            (aa*(c[0]-b[0])+bb*(a[0]-c[0])+cc*(b[0]-a[0]))/d)
    return center,max(dist(center,p) for p in (a,b,c))


@lru_cache(maxsize=192)
def enclosing_circle(vertices):
    points=list(vertices); Random(0).shuffle(points)
    circle=(points[0],0.)
    for i,a in enumerate(points):
        if dist(a,circle[0])<=circle[1]+1e-9:
            continue
        circle=(a,0.)
        for j,b in enumerate(points[:i]):
            if dist(b,circle[0])<=circle[1]+1e-9:
                continue
            circle=diameter_circle(a,b)
            for c in points[:j]:
                if dist(c,circle[0])>circle[1]+1e-9:
                    circle=circle3(a,b,c)
    # 最终覆盖半径取全部顶点到圆心的最大距离，而非直接信任增量算法的半径。
    return circle[0],max(dist(circle[0],p) for p in vertices)


def guaranteed_position(region: HardRegion,a,b=None,radius=19.99):
    vertices=region.vertices
    center,r=enclosing_circle(vertices)
    if r>radius:
        return None
    candidates=[center]
    if all(dist(a,v)<=radius for v in vertices):
        candidates.append(a)
    if b is not None:
        dx,dy=b[0]-a[0],b[1]-a[1]; length2=dx*dx+dy*dy
        lo,hi=0.,1.
        if length2:
            for v in vertices:
                projection=((v[0]-a[0])*dx+(v[1]-a[1])*dy)/length2
                residual=(v[0]-a[0])**2+(v[1]-a[1])**2-projection**2*length2
                if residual>radius**2:
                    lo,hi=1.,0.; break
                half=sqrt(max(0.,radius**2-residual)/length2)
                lo,hi=max(lo,projection-half),min(hi,projection+half)
            if lo<=hi:
                candidates.append((a[0]+(lo+hi)/2*dx,a[1]+(lo+hi)/2*dy))
    # 循环投影仅提供候选可行点，其本身不构成覆盖保证。
    q=a
    for _ in range(24):
        for v in vertices:
            distance=dist(q,v)
            if distance>radius:
                q=(v[0]+(q[0]-v[0])*radius/distance,v[1]+(q[1]-v[1])*radius/distance)
    candidates.append(q)
    valid=[q for q in candidates if region.verify_cover((q,),radius)]
    return min(valid,key=lambda q:(dist(a,q)+(dist(q,b) if b is not None else 0),q)) if valid else None


@lru_cache(maxsize=128)
def finite_cover(region: HardRegion,radius=19.99):
    candidates={c.center for c in region.cells}
    candidates.update(p for c in region.cells for p in c.corners)
    # 共享网格顶点覆盖2乘2单元组，再逐个核验裁剪后的单元多边形。
    remaining=set(range(len(region.cells))); centers=[]
    buckets={}
    for i,c in enumerate(region.cells):
        buckets.setdefault((floor(c.x/20),floor(c.y/20)),[]).append(i)
    sets=[]
    for q in sorted(candidates):
        ix,iy=floor(q[0]/20),floor(q[1]/20)
        covered=frozenset(i for dx in (-1,0,1) for dy in (-1,0,1) for i in buckets.get((ix+dx,iy+dy),())
                          if all(dist(v,q)<=radius for v in region.polygons[i]))
        if covered:
            sets.append((q,covered))
    while remaining:
        q,covered=max(sets,key=lambda item:(len(item[1]&remaining),-item[0][0],-item[0][1]))
        live=covered&remaining
        if not live:
            raise ValueError('configured grid is not optically coverable')
        centers.append(q); remaining.difference_update(live)
    return tuple(sorted(centers))


def optical_route(region,start,radius=19.99):
    centers=finite_cover(region,radius)
    mx=sum(p[0] for p in centers)/len(centers); my=sum(p[1] for p in centers)/len(centers)
    xx=sum((p[0]-mx)**2 for p in centers); yy=sum((p[1]-my)**2 for p in centers)
    xy=sum((p[0]-mx)*(p[1]-my) for p in centers)
    angle=.5*atan2(2*xy,xx-yy); u,v=cos(angle),sin(angle)
    order=tuple(sorted(centers,key=lambda p:(u*p[0]+v*p[1],-v*p[0]+u*p[1],p)))
    return min((order,order[::-1]),key=lambda path:dist(start,path[0])+sum(dist(a,b) for a,b in zip(path,path[1:])))


def along_route_cover(region,a,b,radius=19.99,max_points=3):
    length=dist(a,b)
    if not length:
        return (a,) if region.verify_cover((a,),radius) else ()
    u=((b[0]-a[0])/length,(b[1]-a[1])/length)
    projected=[((p[0]-a[0])*u[0]+(p[1]-a[1])*u[1],
                -(p[0]-a[0])*u[1]+(p[1]-a[1])*u[0]) for p in region.vertices]
    offset=max(abs(p[1]) for p in projected)
    if offset>=radius:
        return ()
    half=sqrt(radius**2-offset**2)
    lo,hi=min(p[0] for p in projected),max(p[0] for p in projected)
    if lo < -half or hi > length+half:
        return ()
    count=max(1,ceil((hi-lo)/(2*half)))
    if count>max_points:
        return ()
    positions=tuple((a[0]+t*u[0],a[1]+t*u[1]) for t in
                    (max(0.,min(length,lo+(j+.5)*(hi-lo)/count)) for j in range(count)))
    return positions if region.verify_cover(positions,radius) else ()
