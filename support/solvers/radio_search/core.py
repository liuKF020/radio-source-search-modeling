from __future__ import annotations
import math, re
from itertools import combinations
from shapely.ops import unary_union
from scipy.stats import qmc
QUASI=qmc.Sobol(3,scramble=False).random_base2(9)
import numpy as np
from shapely.geometry import Point, Polygon
from scipy.spatial.distance import cdist

D=1800.0

def ring(n,r):
    t=2*np.pi*np.arange(n)/n
    return np.c_[r*np.cos(t),r*np.sin(t)]

def outerdisk(xy,r,n=96):
    # 外接正多边形包住真实圆盘，取交时避免误删边缘可行位置。
    t=2*np.pi*np.arange(n)/n
    rr=r/np.cos(np.pi/n)+1e-7
    return Polygon(np.c_[xy[0]+rr*np.cos(t),xy[1]+rr*np.sin(t)])

DOMAIN=outerdisk((0.,0.),D,256)

def negdisk(xy,r):
    # 排除圆盘采用内缩多边形，保留毫米级边界余量。
    return Point(xy).buffer(r-0.001,quad_segs=64)

def reps(poly):
    if poly.is_empty:raise RuntimeError('empty feasible set')
    c=poly.centroid
    # 质心可能位于可行域空洞内，此时改用域内代表点，避免反复在已排除位置清除。
    if not poly.covers(c):c=poly.representative_point()
    q=np.array([c.x,c.y])
    cs=np.asarray(poly.convex_hull.exterior.coords)[:-1]
    rad=np.sqrt(((cs-q)**2).sum(1)).max()
    return q,float(rad)

# 路径计算只使用公开观测形成的位置估计，不访问真实源位置。
def open_route(current,coords,tries=2,relocate=False):
    n=len(coords)
    if n==0:return []
    pts=np.vstack([current,np.asarray(coords)]);d=cdist(pts,pts)
    best=None;bestcost=float('inf')
    firsts=np.argsort(d[0,1:])[:min(tries,n)]+1
    # 多个近邻起点分别生成贪心路线，再以2-opt和单点重定位改进开放路径。
    for first in firsts:
        unused=set(range(1,n+1));unused.remove(int(first));order=[0,int(first)]
        while unused:
            nxt=min(unused,key=lambda j:d[order[-1],j]);order.append(nxt);unused.remove(nxt)
        for _ in range(30):
            gain=1e-7;ij=None
            for i in range(1,n):
                for j in range(i+1,n+1):
                    diff=d[order[i-1],order[i]]-d[order[i-1],order[j]]
                    if j<n:diff+=d[order[j],order[j+1]]-d[order[i],order[j+1]]
                    if diff>gain:gain=diff;ij=(i,j)
            relocate_move=None
            if relocate:
                for i in range(1,n+1):
                    node=order[i];removed=order[:i]+order[i+1:]
                    rem=d[order[i-1],node]
                    if i<n:rem+=d[node,order[i+1]]-d[order[i-1],order[i+1]]
                    for j in range(1,len(removed)+1):
                        ins=d[removed[j-1],node]
                        if j<len(removed):ins+=d[node,removed[j]]-d[removed[j-1],removed[j]]
                        gg=rem-ins
                        if gg>gain:gain=gg;ij=None;relocate_move=(i,j)
            if relocate_move is not None:
                i,j=relocate_move;node=order.pop(i);order.insert(j,node)
            elif ij is None:break
            else:
                i,j=ij;order[i:j+1]=order[i:j+1][::-1]
        val=sum(d[a,b] for a,b in zip(order[:-1],order[1:]))
        if val<bestcost:bestcost=val;best=order[1:]
    return [j-1 for j in best]

def insert_targets_ordered(current,coords,si,ti):
    pts=np.vstack([current,np.asarray(coords)]);d=cdist(pts,pts)
    order=[0]+[j+1 for j in si]
    todo=set(j+1 for j in ti)
    while todo:
        # 按次优与最优插入代价之差选择任务，并允许插入开放路径末端。
        chosen=None;chosen_opts=None;best_regret=-float('inf')
        for j in todo:
            opts=[]
            for k in range(1,len(order)+1):
                cost=d[order[k-1],j]
                if k<len(order):cost+=d[j,order[k]]-d[order[k-1],order[k]]
                opts.append((cost,k))
            opts.sort()
            regret=opts[1][0]-opts[0][0] if len(opts)>1 else 1e6
            # 优先插入位置选择余地最小的任务，防止后续插入使其代价骤增。
            if regret>best_regret:best_regret=regret;chosen=j;chosen_opts=opts
        order.insert(chosen_opts[0][1],chosen);todo.remove(chosen)
    return [j-1 for j in order[1:]]

class FeasibleRegionPolicy:
    def __init__(self, problem, measure, clear, layout='q3_7', mode='mixed', ready_radius=120, scan_radius=50, sites_override=None, observer=None):
        self.problem=problem;self.measure_api=measure;self.clear_api=clear
        self.observer=observer
        self.mode=mode;self.ready_radius=ready_radius;self.scan_radius=scan_radius
        if layout.startswith('q3r_'):
            _,nn,rr=layout.split('_');self.sites=np.vstack([[0,0],ring(int(nn),float(rr))])
        elif layout=='q3_7':self.sites=np.vstack([[0,0],ring(7,1000)])
        elif layout=='q4_25':self.sites=np.vstack([[0,0],ring(8,995),ring(16,1840)])
        elif layout=='q4_21':self.sites=np.vstack([[0,0],ring(8,995),ring(12,1864)])
        else:raise ValueError(layout)
        if sites_override is not None:self.sites=np.asarray(sites_override,dtype=float).copy()
        if self.problem==3 and 'start' in mode:
            ss=float(re.search(r'start(\d+)',mode).group(1));self.sites[0]=[ss,0.]
        self.site_disks=[negdisk(q,1000) for q in self.sites]
        self.tris=[];self.tri_at={i:[] for i in range(len(self.sites))}
        if problem==4 and '_neg' in mode:
            cds=[negdisk(q,1000) for q in self.sites]
            for idx in combinations(range(len(self.sites)),3):
                if max(np.linalg.norm(self.sites[i]-self.sites[j]) for i,j in combinations(idx,2))>1999.9:continue
                reg=Polygon(self.sites[list(idx)])
                if reg.area<1e-8:continue
                for i in idx:
                    reg=reg.intersection(cds[i])
                    if reg.is_empty:break
                if not reg.is_empty and reg.area>0:
                    ti=len(self.tris);self.tris.append((set(idx),reg))
                    for i in idx:self.tri_at[i].append(ti)
        self.pending=set(range(1,len(self.sites)));self.pos=np.zeros(2);self.receiver=1
        self.active=set();self.cleared=set();self.found=set();self.P={c:DOMAIN for c in range(1,21)}
        self.rep={};self.negative={c:set() for c in range(1,21)}
        self.obs={c:0 for c in range(1,21)};self.actions=0;self.fullscan_positions=[]
        self.posobs={c:[] for c in range(1,21)};self.negobs={c:[] for c in range(1,21)}
    def observe(self, action, q, channel, result):
        if self.observer is not None:self.observer(self,action,np.asarray(q),channel,result)
    def target_rep(self,c):
        if c not in self.rep:
            q,r=reps(self.P[c])
            self.rep[c]=(q,r)
        return self.rep[c]
    def update_poly(self,c,p):
        if p.is_empty:raise RuntimeError(f'empty region channel{c}')
        self.P[c]=p;self.rep.pop(c,None)
    def clear(self,q,c):
        self.actions+=1
        if self.actions>6000:raise RuntimeError('action budget')
        ans=self.clear_api(q,c);self.pos=np.asarray(q).copy()
        if ans=='success':
            self.found.add(c);self.cleared.add(c);self.active.discard(c)
        else:
            self.update_poly(c,self.P[c].difference(negdisk(q,20)))
        self.observe('clear',q,c,ans)
        return ans
    def impose_radius_order(self,c,s,n):
        # 全向源有信号点s比无信号点n更接近源，由距离平方差得到线性半平面约束。
        v=np.asarray(n)-np.asarray(s);dd=np.linalg.norm(v)
        if dd<1e-9:return
        u=v/dd;perp=np.array([-u[1],u[0]])
        b=(np.dot(n,n)-np.dot(s,s))/(2*dd)+1e-6
        if b>1800.3:return
        if b<-1800.3:raise RuntimeError('radius ordering contradicts domain')
        h=u*b
        hp=Polygon([h+perp*4000,h-perp*4000,h-perp*4000-u*5000,h+perp*4000-u*5000])
        self.update_poly(c,self.P[c].intersection(hp))

    def measure(self,q,c,site=None):
        self.actions+=1
        ans,theta=self.measure_api(q,c);self.pos=np.asarray(q).copy();self.receiver=c
        if ans=='no_signal':
            self.negobs[c].append(np.asarray(q).copy())
            if self.problem==3 and 'radii' in self.mode:
                for pp in self.posobs[c]:self.impose_radius_order(c,pp,q)
            if site is not None:
                self.negative[c].add(site)
                if self.tris:
                    pieces=[self.tris[t][1] for t in self.tri_at[site] if self.tris[t][0].issubset(self.negative[c])]
                    if pieces:
                        new=self.P[c].difference(unary_union(pieces))
                        if new.is_empty and c not in self.found:self.P[c]=new;self.rep.pop(c,None)
                        else:self.update_poly(c,new)
            if self.problem==3:
                new=self.P[c].difference(negdisk(q,1000))
                # 未发现频道的空可行域表示无需再为其安排清除目标。
                if new.is_empty and c not in self.found:self.P[c]=new;self.rep.pop(c,None)
                else:self.update_poly(c,new)
        elif ans=='near':
            # 近距离反馈后不移动、不切频道，立即在当前点清除。
            self.found.add(c);self.active.add(c)
            if self.clear(q,c)!='success':raise RuntimeError('near invariant')
        elif ans=='direction':
            self.posobs[c].append(np.asarray(q).copy())
            if self.problem==3 and 'radii' in self.mode:
                for nn in self.negobs[c]:self.impose_radius_order(c,q,nn)
            self.found.add(c);self.active.add(c);self.obs[c]+=1
            aa=np.radians([theta-1.0051,theta+1.0051])
            # 测向角域保留数值余量，再与1500米接收距离外包圆盘求交。
            vectors=np.c_[np.cos(aa),np.sin(aa)]*1600
            wedge=Polygon(np.vstack([q,np.asarray(q)+vectors]))
            poly=self.P[c].intersection(wedge).intersection(outerdisk(q,1500))
            self.update_poly(c,poly)
        self.observe('measure',q,c,dict(result=ans,svd_deg=theta))
        return ans
    def post_clear(self):
        q=self.pos.copy()
        if 'active' in self.mode:
            for c in sorted(self.active):
                z,r=self.target_rep(c)
                dd=np.linalg.norm(z-q)
                if r<=40 or dd>1200 or dd<1e-7:continue
                cs=np.asarray(self.P[c].convex_hull.exterior.coords)[:-1]
                cov=(cs-z).T@(cs-z)
                eig,vec=np.linalg.eigh(cov);axis=vec[:,-1]
                uu=(z-q)/dd;sine=abs(axis[0]*uu[1]-axis[1]*uu[0])
                pred=dd*np.tan(np.radians(1.0051))/max(sine,0.001)
                # 用主轴交会角估计补测后的尺度，预计收缩充分时才在清除点复测。
                if pred<0.65*r:self.measure(q,c)
        if self.problem==3 and ('replace' in self.mode or 'snow' in self.mode):
            unknown=[c for c in range(1,21) if c not in self.found]
            if len(self.found)==16:self.pending.clear()
            elif unknown:
                for j in self.fixed_order:
                    if j not in self.pending:continue
                    cov=unary_union([self.site_disks[k] for k in self.pending if k!=j])
                    # 仅当其他待测点仍覆盖全部未知可行区域时，才删去冗余检测任务。
                    if unary_union([self.P[c] for c in unknown]).difference(cov).is_empty:self.pending.discard(j)


    def try_replace(self):
        if self.problem!=3 or 'replace' not in self.mode or not self.pending or len(self.found)==16:return
        unknown=[c for c in range(1,21) if c not in self.found]
        if not unknown:return
        q=self.pos.copy();remain=unary_union([self.P[c] for c in unknown]).difference(negdisk(q,1000))
        # 检验当前点补扫与其余检测点能否共同替代一个未来检测站。
        replaced=None
        for j in self.fixed_order:
            if j not in self.pending:continue
            cov=unary_union([self.site_disks[k] for k in self.pending if k!=j])
            if remain.difference(cov).is_empty:
                replaced=j;break
        if replaced is None:return
        for c in unknown:
            if len(self.found)==16:break
            self.measure(q,c)
        self.pending.discard(replaced)

    def service(self,c):
        for _ in range(120):
            q,r=self.target_rep(c)
            if 'approach' in self.mode and r>150 and self.posobs[c]:
                # 定位区域较大时，先沿最近正观测方向接近，并侧移形成新的交会基线。
                s=self.posobs[c][-1];u=q-s;dd=np.linalg.norm(u)
                if dd>1e-6:
                    u=u/dd;v=np.array([-u[1],u[0]])
                    p=q-0.4*r*u
                    q1=p+50*v;q2=p-50*v
                    p=q1 if np.linalg.norm(q1-self.pos)<np.linalg.norm(q2-self.pos) else q2
                    self.measure(p,c)
                    if c in self.cleared:self.post_clear();return
                    continue
            if 'inset'  in self.mode and r<19.99:
                # 在整个可行域仍落入20米清除圆的条件下，将清除点向当前位置内移。
                vec=self.pos-q;dd=np.linalg.norm(vec)
                if dd>1e-10:q=q+vec/dd*min(19.99-r,dd)
            if self.clear(q,c)=='success':
                self.try_replace()
                self.post_clear()
                return
            self.measure(q,c)
            if c in self.cleared:return
        raise RuntimeError('service limit')
