"""保持固定检测任务先序的开放路径优化。"""
from __future__ import annotations
import numpy as np
from scipy.spatial.distance import cdist
from .core import insert_targets_ordered


def ordered_improve(current,coords,scan_indices,target_indices,rounds=30):
    """后悔值插入、清除任务重定位和保持先序的2-opt改进。
    每次接受的修改均严格缩短参考点开放路径的长度。
    """
    order=insert_targets_ordered(current,coords,scan_indices,target_indices)
    n=len(order)
    if n<2:return order
    pts=np.vstack([current,np.asarray(coords)]);d=cdist(pts,pts)
    route=[0]+[i+1 for i in order];targets=set(i+1 for i in target_indices);scans=set(i+1 for i in scan_indices)
    for _ in range(rounds):
        gain=1e-7;move=None
        for i in range(1,n+1):
            # 单点重定位只移动清除任务，固定检测点的相对先序保持不变。
            node=route[i]
            if node not in targets:continue
            removed=route[:i]+route[i+1:]
            saving=d[route[i-1],node]
            if i<n:saving+=d[node,route[i+1]]-d[route[i-1],route[i+1]]
            for j in range(1,len(removed)+1):
                cost=d[removed[j-1],node]
                if j<len(removed):cost+=d[node,removed[j]]-d[removed[j-1],removed[j]]
                if saving-cost>gain:gain=saving-cost;move=('relocate',i,j)
        for i in range(1,n):
            count=int(route[i] in scans)
            for j in range(i+1,n+1):
                count+=int(route[j] in scans)
                if count>1:break
                # 反转区间最多包含一个固定检测点，从而不会颠倒检测先序。
                saving=d[route[i-1],route[i]]-d[route[i-1],route[j]]
                if j<n:saving+=d[route[j],route[j+1]]-d[route[i],route[j+1]]
                if saving>gain:gain=saving;move=('reverse',i,j)
        if move is None:break
        kind,i,j=move
        if kind=='relocate':node=route.pop(i);route.insert(j,node)
        else:route[i:j+1]=route[i:j+1][::-1]
    return [i-1 for i in route[1:]]
