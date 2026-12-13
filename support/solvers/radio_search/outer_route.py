"""根据当前公开观测得到的清除任务，选择剩余外圈的起点与行进方向。

各候选均保持圆周顺序，略去已经执行的检测任务，不移动或删除待执行检测点。
原路线始终作为候选，仅在完整参考任务路线的预计用时下降时采用新次序。"""
import numpy as np
from .routing import ordered_improve

def choose_outer_route(policy,tasks,coords,plans,reference_order):
    key=(policy.actions,tuple(tasks))
    if key in policy.phase_cache:return list(policy.phase_cache[key])
    index={node:i for i,(kind,node) in enumerate(tasks) if kind=='scan'}
    targets=[i for i,(kind,node) in enumerate(tasks) if kind=='clear']
    def route(scan_order):
        return ordered_improve(policy.pos,coords,scan_order,targets)
    def cost(order):
        # 按任务入口、出口及内部服务代价估算用时，移动距离按5米每秒计费。
        at=policy.pos;total=0.
        for i in order:
            plan=plans[i]
            total+=np.linalg.norm(plan['entry']-at)/5+plan['cost'];at=plan['exit']
        return float(total)
    best=route(reference_order);original=list(best);old_cost=best_cost=cost(best)
    orders={tuple(reference_order)}
    for start in sorted(index):
        # 枚举每个剩余外圈点为入口及顺、逆时针两个方向，已执行点不再加入。
        for direction in (1,-1):
            nodes=[9+(start-9+direction*j)%12 for j in range(12)]
            orders.add(tuple(index[i] for i in nodes if i in index))
    for sequence in sorted(orders):
        candidate=route(sequence);value=cost(candidate)
        if value<best_cost-2.:
            # 预计收益超过2秒才接受新的次序，减少无实质收益的重排。
            best=candidate;best_cost=value
    policy.phase_cache[key]=tuple(best)
    if best!=original:
        policy.phase_events.append(dict(actions=policy.actions,
            old_order=[tasks[i] for i in original],new_order=[tasks[i] for i in best],
            reference_saved_s=old_cost-best_cost))
    return best
