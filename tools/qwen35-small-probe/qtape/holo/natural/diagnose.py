"""Post-opening diagnosis and symbolic GF(2) checks. Does not change the sealed scorer."""
from functools import reduce
from operator import xor
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import score
import custody as c
from custody import d,check,w


def linear(v,mask):
    return reduce(xor,(v[k] for k in range(len(v)) if (mask>>k)&1),0)


def certify(k):
    """One symbolic word lane. Integer bits stand for independent GF(2) variables."""
    n=len(k)
    cols=[sum(((int(key[j])>>b)&1)<<i for i,key in enumerate(k)) for b in (0,1) for j in range(32)]
    # Column basis, descending, independent of the guest's low-pivot row elimination.
    basis={}
    for j in reversed(range(64)):
        v,u=cols[j],1<<j
        while v:
            p=v.bit_length()
            if p not in basis:
                basis[p]=v,u
                break
            v^=basis[p][0]
            u^=basis[p][1]
    check(len(basis)==n,"rank")
    dual=[]
    for i in range(n):
        v,u=1<<i,0
        while v:
            a,b=basis[v.bit_length()]
            v^=a
            u^=b
        check(linear(cols,u)==1<<i,"dual witness")
        dual.append(u)
    owner=[1<<j for j in range(64)]
    vals=[1<<(64+i) for i in range(n)]
    anchor=[linear(owner,m) for m in dual]

    def state(x):
        return [a^linear(x,r) for a,r in zip(owner,cols,strict=True)]
    def read(t,i):
        return linear(t,dual[i])^anchor[i]
    def put(t,i,x):
        delta=read(t,i)^x
        return [z^(delta if (row>>i)&1 else 0) for row,z in zip(cols,t,strict=True)]
    initial=state(vals)
    for i in range(n):
        check(read(initial,i)==vals[i],"extraction")
        updated=list(vals)
        updated[i]=1<<(64+n)
        check(put(initial,i,updated[i])==state(updated),"replacement")
    t=initial
    for i in range(0,n,2):
        a,b=read(t,i),read(t,i+1)
        t=put(put(t,i,b),i+1,a)
    check(t==state([vals[i^1] for i in range(n)]),"exchange")
    for i in reversed(range(n)):
        t=put(t,i,0)
    check(t==owner,"return")
    return n


def nearest(z):
    x=z[:,:2].astype(float)
    x/=np.linalg.norm(x,axis=3,keepdims=True)
    return (x[:,1]@x[:,0].transpose(0,2,1)).argmax(-1)


def diagnostic():
    opening=c.read(d.file("opening.json"))
    c.seal(opening["seal"])
    meta,_,_,bank=c.verify()
    key=bytes.fromhex(opening["key"])
    blobs,x=d.sample(key)
    check(d.design(key,blobs)==meta,"materials")
    j=c.scenes(bank,blobs[1])
    h=bank["vectors"]["h"][np.frombuffer(blobs[1],"<u4")].reshape(d.N,3,32,-1)
    result={}
    pred=score.unpack(bank,"residual")
    f=np.arange(d.N)[:,None]
    count=0
    for n in w.SIZES:
        q13=[]
        for frame,scene in enumerate(j):
            keys,_,seed=w.inputs(scene,n,frame)
            count+=certify(keys[0])
            seq=[]
            for step in (0,1):
                order=w.probes(n,seed,step)[1]
                route=bank["taps"][f"r0_{n}"][frame,step,1]
                seq.append(route[np.argsort(order)])
            check(np.array_equal(*seq),"changed routing")
            q13.append(seq[0])
        chosen=np.asarray(q13)
        goal=np.arange(n)[None]
        picks={k:nearest(z[:,:,:n]) for k,z in [("camera",x),("raw_hidden",h),("float_J",j)]}
        picks["Q13"]=chosen
        misses={k:int((v!=goal).sum()) for k,v in picks.items()}
        diffs={k:int((v!=chosen).sum()) for k,v in picks.items()}
        vals=x[:,2,:n]
        diff=vals-vals[:,np.arange(n)^1]
        out=pred["single"][:,:n]
        base=score.decision((out*diff).sum(-1))
        shifted=score.decision((out[f,chosen]*diff).sum(-1))
        miss=chosen!=goal
        result[str(n)]=dict(total=chosen.size,misses=misses,route_changes=diffs,
            newly_wrong=int((shifted<base).sum()),accidentally_corrected=int((shifted>base).sum()),
            wrong_address_right_decision=int(((shifted==1)&miss).sum()),
            wrong_address_wrong_decision=int(((shifted==0)&miss).sum()),
            scenes_with_address_error=int(miss.any(1).sum()))
        check(np.all(shifted[~miss]==base[~miss]),"unexpected change")
    return dict(status="post-opening",symbolic_enrollments=4*d.N,symbolic_replacements=count,
                max_independent_bits_per_lane=64+32+1,diagnosis=result)


if __name__=="__main__":
    out=diagnostic()
    path=d.file("diagnosis.json")
    if sys.argv[1:]==["--publish"]:
        d.store(path,out)
    check(out==c.read(path),"diagnostic drift")
    print(out)
