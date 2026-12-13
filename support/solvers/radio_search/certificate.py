"""使用Python整数运算独立核验有限矩形覆盖保证。

检测点坐标固定为六位小数，矩形边界为有限二进制有理数。
统一缩放后，距离与包含条件均可用整数精确比较。
SciPy仅提供候选凸包顶点次序，其凸性和矩形包含关系仍须逐项整数核验。"""
from fractions import Fraction
import numpy as np
from scipy.spatial import ConvexHull


def verify(cert):
    # 缩放同时容纳六位小数坐标和二叉细分边界，后续谓词全部用整数计算。
    scale=10**6*2**18
    def integer(value):
        v=Fraction(str(value))*scale
        if v.denominator!=1:raise AssertionError('not representable on exact grid')
        return v.numerator
    points=[(integer(x),integer(y)) for x,y in cert['sites']]
    pfloat=np.asarray(cert['sites'])
    records={tuple(integer(v) for v in row[:4]):row for row in cert['leaves']}
    if len(records)!=len(cert['leaves']):raise AssertionError('duplicate boxes')
    radius=integer(cert['domain_radius_m']);radio=1000*scale
    used=set();visited=0;outside=0
    def cross(a,b,c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    stack=[(-radius,radius,-radius,radius,0)]
    while stack:
        # 遍历完整细分树：接受有记录的矩形，排除源域外矩形，其余继续四分。
        xmin,xmax,ymin,ymax,depth=stack.pop();visited+=1
        key=(xmin,xmax,ymin,ymax)
        if key in records:
            used.add(key);row=records[key];idx=row[5]
            if len(set(idx))<3:raise AssertionError('not enough witness sites')
            corners=[(xmin,ymin),(xmax,ymin),(xmax,ymax),(xmin,ymax)]
            for i in idx:
                # 圆盘是凸集，四角距离均不超接收半径即可覆盖整个矩形。
                s=points[i]
                for p in corners:
                    if (s[0]-p[0])**2+(s[1]-p[1])**2>radio**2:
                        raise AssertionError('distance test failed')
            # 浮点凸包仅用于排序，全部凸性与包含条件仍由整数叉积核验。
            hull=ConvexHull(pfloat[idx]);polygon=[points[idx[j]] for j in hull.vertices]
            if len(polygon)<3:raise AssertionError('degenerate polygon')
            area=sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(polygon,polygon[1:]+polygon[:1]))
            if area<=0:raise AssertionError('orientation/area failed')
            for a,b in zip(polygon,polygon[1:]+polygon[:1]):
                if a==b:raise AssertionError('duplicate edge')
                if any(cross(a,b,p)<0 for p in polygon):
                    raise AssertionError('proposed polygon is not convex supporting hull')
                if any(cross(a,b,p)<0 for p in corners):
                    # 近点凸包包含矩形时，每个源位置的任意闭发射半平面内均有近点。
                    raise AssertionError('box is not inside witness convex hull')
        else:
            dx=max(xmin,0,-xmax);dy=max(ymin,0,-ymax)
            if dx*dx+dy*dy>radius*radius:
                outside+=1;continue
            if depth>=18:raise AssertionError('intersecting box left uncertified')
            if (xmin+xmax)%2 or (ymin+ymax)%2:raise AssertionError('nonintegral subdivision')
            mx=(xmin+xmax)//2;my=(ymin+ymax)//2
            stack.extend([(xmin,mx,ymin,my,depth+1),(mx,xmax,ymin,my,depth+1),
                          (xmin,mx,my,ymax,depth+1),(mx,xmax,my,ymax,depth+1)])
    if len(used)!=len(records):raise AssertionError('unreachable/overlapping unused records')
    return dict(exact_integer_verification_passed=True,observation_coordinate_decimals=6,
                checked_boxes=len(used),outside_boxes=outside,tree_nodes=visited,
                target_domain_radius_m=1800,guaranteed_radio_radius_m=1000,
                method='exact integer distance, convexity, box containment, and complete subdivision checks',
                official_simulator_run=False)
