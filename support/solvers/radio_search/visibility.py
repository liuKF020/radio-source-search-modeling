"""利用接收区域凸性构造与接收半径先验无关的排除区域。
两个点S1、S2有信号而N无信号时，源位置G不能使N位于conv(G,S1,S2)中。
这类G构成以N为顶点、沿N-S1和N-S2展开的锥形区域。
排除时将锥形略微收缩，并裁剪至覆盖目标域的矩形内，以保留数值余量。"""
from __future__ import annotations
import numpy as np
from shapely.geometry import Polygon

def clip_halfplane(vertices, normal, offset):
    if not vertices:return []
    out=[];prev=np.asarray(vertices[-1],dtype=float);fp=float(normal@prev-offset)
    for raw in vertices:
        curr=np.asarray(raw,dtype=float);fc=float(normal@curr-offset)
        if (fp>=0)!=(fc>=0):
            den=fp-fc
            if abs(den)>1e-20:out.append((prev+(curr-prev)*(fp/den)).tolist())
        if fc>=0:out.append(curr.tolist())
        prev,fp=curr,fc
    return out

def negative_shadow(s1,s2,negative,margin_m=1e-5):
    # 由两次阳性观测和一次阴性观测构造禁区；重合或近共线时跳过此次推断。
    n=np.asarray(negative,dtype=float);a=n-np.asarray(s1);b=n-np.asarray(s2)
    da=float(np.linalg.norm(a));db=float(np.linalg.norm(b))
    if min(da,db)<1e-9:return None
    a=a/da;b=b/db;det=float(a[0]*b[1]-a[1]*b[0])
    if abs(det)<1e-10:return None
    if det<0:a,b=b,a
    normal1=np.array([-a[1],a[0]]);normal2=np.array([b[1],-b[0]])
    vertices=[[-1801.,-1801.],[1801.,-1801.],[1801.,1801.],[-1801.,1801.]]
    for normal in (normal1,normal2):
        # 向禁区内部平移边界，避免浮点误差导致误删真实可行位置。
        vertices=clip_halfplane(vertices,normal,float(normal@n)+margin_m)
    if len(vertices)<3:return None
    poly=Polygon(vertices)
    return poly if poly.is_valid and poly.area>1e-9 else None
