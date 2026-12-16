"""Closed-form balance test on opened, disjoint, two-destination paths."""
import hashlib
from itertools import combinations
import json
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import directions as d
from directions import c

REPORT=d.LAB/'neo-infinity-joint-171.json'


def signed(x,probes):
    # Exact classification of the binary64 data against +/- 1/4 probes.
    ratios=[float(v).as_integer_ratio() for v in x]
    scale=max(b for _,b in ratios)
    digits=[a*(scale//b) for a,b in ratios]
    n,q=(1.e-8).as_integer_ratio()
    limit=(4*scale*n)//q
    def one(row):
        value=sum(a*b for a,b in zip(digits,row,strict=True))
        return int(value>limit)-int(value< -limit)
    return np.array([one(row) for row in probes.tolist()],dtype=int)


def balanced(y,mask):
    return all(np.all((y*mask).sum(axis=k)==0) and np.all(mask.sum(axis=k)%2==0) for k in (1,2))


def labels(a,b):
    return a[:,:,None]*b[:,None,:]


def measure():
    x,methods=d.panels()
    _,metadata=c.scenes(bytes.fromhex(c.read('opening.json')['scene']))
    pairs=list(combinations(range(4),2))
    probes=np.random.Generator(np.random.PCG64(171016)).integers(2,size=(32,6,64,2,16))*2-1
    methods={k:methods[k] for k in ['residual','linear','compact','matched']}
    arms={k:np.zeros((32,3),int) for k in methods}
    totals=np.zeros((32,5),int)
    for s,meta in enumerate(metadata):
        ix=np.argsort(meta[4])[::2]
        c.check(np.array_equal(meta[4][ix],np.arange(0,8,2)),'routes')
        for t,(i,j) in enumerate(pairs):
            r,l=ix[i],ix[j]
            def outcomes(v):
                return [np.stack([signed(row,probes[s,t,:,k]) for row in v[s,p]],1)
                        for k,p in enumerate((r,l))]
            a,b=outcomes(x)
            keep=(a.prod(1)==-1)&(b.prod(1)==-1)
            answer=labels(a,b)
            totals[s,:3]+=[64,int(keep.sum()),int(((a==0)|(b==0)).any(1).sum())]
            visible=methods['residual'][1][s,[r,l]].all()
            for gate in (keep,keep&visible):
                mask=np.broadcast_to(gate[:,None,None],answer.shape)
                c.check(balanced(answer,mask),'one-sided leakage')
            totals[s,3]+=int(keep.sum())*int(visible)
            if keep.any():
                broken=np.broadcast_to(keep[:,None,None],answer.shape).copy()
                broken[np.flatnonzero(keep)[0],1,1]=False
                c.check(not balanced(answer,broken),'undetected selection leak')
                totals[s,4]+=1
            for name,(estimate,admit) in methods.items():
                ok=admit[s,[r,l]].all()
                c.check(ok==(name=='compact' or visible),'unmatched availability')
                if not ok:
                    continue
                u,v=outcomes(estimate)
                hits=(labels(u,v)==answer)&keep[:,None,None]
                strict=keep&(u==a).all(1)&(v==b).all(1)
                arms[name][s]+=[int(hits.sum()),int(hits.all((1,2)).sum()),int(strict.sum())]
    planned,eligible,ties,available,broken=map(int,totals.sum(0))
    c.check(planned==12288 and totals[:,1].min()>0 and totals[:,3].min()>0,'support')
    ix=np.random.default_rng(171017).integers(32,size=(50000,32))
    result={}
    def stat(v,mult):
        return dict(numerator=int(v.sum()),denominator=eligible*mult,rate=float(v.sum()/(eligible*mult)),
                    ci95=np.quantile(v[ix].sum(1)/(mult*totals[:,1][ix].sum(1)),[.025,.975]).tolist())
    for name,arr in arms.items():
        result[name]=dict(cells=stat(arr[:,0],4),perfect_grid=stat(arr[:,1],1),factors=stat(arr[:,2],1),
                          two_wrong_factors=int((arr[:,1]-arr[:,2]).sum()))
    raw=result['compact']
    return dict(source=d.HASH,controller=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                planned=planned,eligible=eligible,truth_tie_grids=ties,available=available,
                availability_lost=eligible-available,damaged_detected=broken,
                all_one_sided_bound=.5,live_one_sided_bound=available/(2*eligible),
                perfect_raw=raw['factors']['rate']==1.,counts=totals.tolist(),methods=result,
                residual_minus_linear=stat(arms['residual'][:,0]-arms['linear'][:,0],4))


if __name__=='__main__':
    report=measure()
    if REPORT.exists():
        c.check(report==json.loads(REPORT.read_bytes()),'joint drift')
    else:
        with REPORT.open('x') as f:
            json.dump(report,f,indent=2,sort_keys=True,allow_nan=False)
            f.write('\n')
    print({k:v for k,v in report.items() if k!='counts'})
