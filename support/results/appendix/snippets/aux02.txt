"""Deterministic local scenario generator and billing simulator.

Random draws, geometry thresholds and rounding preserve the archived evaluator.
Hidden source data is used only by evaluation, never passed to a policy.
"""
import math
import hashlib
import struct
import numpy as np

D = 1800.0

class LocalSimulator:
    '''Private ground truth, read only by evaluation harness, not by Policy.'''
    def __init__(self, seed, problem=3, radii='uniform', n_override=None):
        rng=np.random.default_rng(seed)
        n=int(rng.integers(10,17)) if n_override is None else n_override
        channels=rng.choice(np.arange(1,21),n,replace=False)
        rr=D*np.sqrt(rng.random(n));th=rng.random(n)*2*np.pi
        pos=np.c_[rr*np.cos(th),rr*np.sin(th)]
        radius=rng.uniform(1000,1500,n) if radii=='uniform' else np.full(n,1000.)
        angle=rng.uniform(0,2*np.pi,n)
        directional=rng.random(n)<0.5 if problem==4 else np.zeros(n,dtype=bool)
        if problem==4:
            directional[0]=True;directional[-1]=False
        self._truth={int(c):(pos[i],float(radius[i]),float(angle[i]),bool(directional[i])) for i,c in enumerate(channels)}
        self._alive=set(self._truth)
        self.seed=seed;self.position=np.zeros(2);self.receiver=1
        self.t=0.;self.length=0.;self.m=0;self.sw=0;self.f=0;self.k=0
    def _move(self,q):
        dd=float(np.linalg.norm(np.asarray(q)-self.position));self.length+=dd;self.t+=dd/5
        self.position=np.asarray(q).copy()
    def measure(self,q,c):
        self._move(q);self.m+=1;self.t+=5
        if self.receiver!=c:self.t+=1;self.sw+=1
        self.receiver=c
        if c not in self._alive:return ('no_signal',None)
        g,r,psi,dr=self._truth[c];v=np.asarray(q)-g;dist=np.linalg.norm(v)
        if dist>r or (dr and np.dot(v,[math.cos(psi),math.sin(psi)]) < 0):return ('no_signal',None)
        if dist<=5:return ('near',None)
        true=math.degrees(math.atan2(-v[1],-v[0]))%360
        data=struct.pack('!qidd',self.seed,c,float(q[0]),float(q[1]))
        val=int.from_bytes(hashlib.blake2b(data,digest_size=8).digest(),'big')/(2**64-1)
        error=2*val-1
        return ('direction',round((true+error)%360,2)%360)
    def clear(self,q,c):
        self._move(q)
        if c in self._alive and np.linalg.norm(self._truth[c][0]-np.asarray(q))<=20:
            self._alive.remove(c);self.k+=1;self.t+=5;return 'success'
        self.f+=1;self.t+=3;return 'no_target_in_range'
    def result(self):
        return dict(N=len(self._truth),K=self.k,complete=not self._alive,T=self.t,avg=self.t/self.k if self.k else None,
                    L=self.length,M=self.m,S=self.sw,F=self.f)
