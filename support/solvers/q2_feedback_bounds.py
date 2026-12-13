"""第二问全反馈边界计算。

将全部可能的第二次方位反馈划分为扩张角区间，计算后验尺度上界。
候选位置按显式网格比较，所得结果不宣称连续位置空间上的全局最优。
运行：python solvers/q2_feedback_bounds.py"""
import argparse
import json
from math import atan2, cos, degrees, dist, hypot, radians, sin, sqrt
from time import monotonic

from robot.geometry.primitives import clip, disk_polygon
from robot.geometry.enclosing import enclosing_circle

EPS = 1.0051


def safe(q):
    # 同时约束移动预算和首次测向角域两侧边界对应的安全接收条件。
    a,b=q
    return a*a+b*b <= 1000**2+1e-7 and a*a+b*b <= 2000*(a*cos(radians(EPS))-abs(b)*sin(radians(EPS)))+1e-7


def first_region():
    poly = disk_polygon((0.,0.),1500.,count=4096,outer=True)
    e=radians(EPS)
    return clip(clip(poly,sin(e),cos(e),0.),sin(e),-cos(e),0.)


def feedback_bound(q, step_deg=1., circles=False):
    """计算覆盖全部反馈的保守几何上界。

    将第一次方位归一化为零；放宽接收与近距离约束只会扩大后验区域。
    每个真实反馈均包含在某个扩张角区间内，因此枚举区间可给出最坏情形上界。
    """
    base=first_region()
    worst_d=0.;worst_r=0.;lower_d=0.;witness=None;nonempty=0
    bins=round(360/step_deg)
    step=360/bins
    for k in range(bins):
        # 区间半宽叠加测向误差，覆盖该反馈分箱内的全部真实方位。
        theta=(k+.5)*step
        lo,hi=radians(theta-EPS-step/2),radians(theta+EPS+step/2)
        poly=clip(base,-sin(lo),cos(lo),-sin(lo)*q[0]+cos(lo)*q[1])
        poly=clip(poly,sin(hi),-cos(hi),sin(hi)*q[0]-cos(hi)*q[1])
        if not poly:
            continue
        nonempty+=1
        diameter=max(dist(a,b) for a in poly for b in poly)
        worst_d=max(worst_d,diameter)
        if circles:
            worst_r=max(worst_r,enclosing_circle(poly)[1])
            # 同一精确反馈下的一对可行源位置，其距离给出后验直径下界。
            lo0,hi0=radians(theta-1.),radians(theta+1.)
            exact=clip(base,-sin(lo0),cos(lo0),-sin(lo0)*q[0]+cos(lo0)*q[1])
            exact=clip(exact,sin(hi0),-cos(hi0),sin(hi0)*q[0]-cos(hi0)*q[1])
            if exact:
                middle=tuple(sum(p[i] for p in exact)/len(exact) for i in (0,1))
                interior=[tuple(.99*p[i]+.01*middle[i] for i in (0,1)) for p in exact]
                valid=[p for p in interior if 5<hypot(*p)<=1500 and 5<dist(p,q)<=1500
                       and abs(degrees(atan2(p[1],p[0])))<=1.
                       and abs((degrees(atan2(p[1]-q[1],p[0]-q[0]))-theta+180)%360-180)<=1.]
                if valid:
                    pair=max(((a,b) for a in valid for b in valid),key=lambda ab:dist(*ab))
                    if dist(*pair)>lower_d:
                        lower_d=dist(*pair)
                        witness=dict(second_bearing_deg=theta,points=pair,compatible_radius_m=1500)
    # 近距离反馈的后验位于5米圆盘内，直径上界至少计入10米。
    return dict(diameter_upper_m=max(10.,worst_d),
                diameter_lower_m=lower_d if circles else None,lower_witness=witness,
                circle_radius_upper_m=max(5.,worst_r) if circles else None,
                nonempty_feedback_bins=nonempty)


def analytic_point(budget, metric):
    length=1500.
    a=(2*length*budget**2/(length**2+budget**2) if metric=='area'
       else 3*length*budget**2/(2*length**2+budget**2))
    return a,sqrt(max(0.,budget**2-a*a))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--grid-steps',type=int,nargs='+',default=[100,50,25])
    parser.add_argument('--search-angle-step',type=float,default=.25)
    parser.add_argument('--verify-angle-step',type=float,default=.02)
    args=parser.parse_args()
    start=monotonic()
    rows=[]
    candidates={f'baseline_{a}_{b}':(a,b) for a,b in ((300,200),(500,300),(800,200),(900,100))}
    for budget in (200,400,600,800,1000):
        for metric in ('area','diameter'):
            candidates[f'analytic_{metric}_B{budget}']=analytic_point(budget,metric)
    for a,b in ((300,200),(500,300),(800,200),(900,100)):
        candidates[f'equal_budget_diameter_{a}_{b}']=analytic_point(hypot(a,b),'diameter')
    for step in args.grid_steps:
        qs=[(a,b) for a in range(0,1001,step) for b in range(step,1001,step) if safe((a,b))]
        evaluations=[(feedback_bound(q,args.search_angle_step)['diameter_upper_m'],q) for q in qs]
        value,q=min(evaluations)
        rows.append(dict(grid_step_m=step,candidate_count=len(qs),best_q=q,search_upper_m=value))
        candidates[f'grid_{step}_winner']=q
    comparisons=[]
    for name,q in candidates.items():
        comparisons.append(dict(name=name,q=q,safe=safe(q),move_and_measure_s=hypot(*q)/5+5,
                                **feedback_bound(q,args.verify_angle_step,True)))
    print(json.dumps(dict(first_position=[0,0],first_bearing_deg=0,error_halfwidth_deg=EPS,
                         radius_upper_m=1500,method='all-feedback outer bins; position grid is NOT a global certificate',
                         search_angle_step_deg=args.search_angle_step,
                         verification_angle_step_deg=args.verify_angle_step,
                         grids=rows,comparisons=comparisons,wall_s=monotonic()-start),indent=2))


if __name__=='__main__':
    main()
