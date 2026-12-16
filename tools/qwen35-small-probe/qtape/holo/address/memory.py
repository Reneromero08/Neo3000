"""CatCAS explicit GDN intervention. No raw images, receiver or paired control bank."""
import hashlib
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace

import numpy as np

ENC="198a4943a19c398bb2c8666c89b174bcfc9ea57bba53211c3e7ae41b683e4a24"


def encoder():
    p=Path("bin")/("g-addressenc-"+ENC[:14])
    if p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest()!=ENC:
        raise ValueError("encoder")
    return SimpleNamespace(**runpy.run_path(str(p)))


def hidden(a,enc,name):
    return [a.MASK[0],"bin/g-mpnet-"+a.MP[:14],"bin/g-addressx-"+enc.SOURCE[:14],
            "relay/"+name+"-vectors.npz","relay/"+name+"-control.npz"]


def witness(ops,history,gates):
    """Independent FP64 recurrence on occupied coordinates. Check all inactive cells."""
    s=np.zeros((16,35,16))
    decay=np.exp(gates[0].astype(float))[:,None,None]
    beta=gates[1].astype(float)[:,None,None]
    trace=hashlib.sha256()
    reads=[]
    errors=np.zeros(4)
    for (q0,k0,v0),(state,y,g) in zip(ops,history,strict=True):
        if (not np.array_equal(gates,g) or state.shape!=(16,128,128) or
            np.any(state[:,35:]) or np.any(state[:,:35,16:]) or np.any(y[:,35:])):
            raise ValueError("state support")
        trace.update(state.tobytes())
        # Signals are repeated across heads. Inputs are either unit or zero.
        k=k0[0,:16].astype(float)
        q=q0[0,:16].astype(float)
        v=v0[0,:35].astype(float)
        s*=decay
        s+=beta*(v-s@k)[:,:,None]*k
        active=state[:,:35,:16].astype(float)
        target=y[:,:35]
        observed=active@q/np.sqrt(128)
        predicted=s@q/np.sqrt(128)
        errors=np.maximum(errors,[np.max(abs(active-s)),np.max(abs(observed-target)),
                                  np.max(abs(predicted-target)),np.max(abs(predicted[:,32:]-target[:,32:]))])
        if np.any(q):
            reads.append(target.copy())
        elif np.any(y):
            raise ValueError("write or blank leak")
    return np.asarray(reads),errors,trace.digest()


def main(role,controller,encoded):
    enc=encoder()
    tap,u,b,c,env=enc.boot()
    api,rig,driver,a,tr,t,e,d=env
    name=tap.ID
    c.need(role=="memory" and api.pin("g-addressmem",controller).resolve()==Path(__file__).resolve(),"role")
    protected=hidden(a,enc,name)
    a.masked(protected)
    pr=api.load("g-addressprotocol",enc.PROTOCOL)
    rec=json.loads(t.read(e,Path("relay")/(name+"-encode.json"),encoded))
    c.need(rec["controller"]==ENC and rec["source"]==enc.SOURCE and rec["pilot"]==enc.PILOT,"lineage")
    pilot=json.loads(t.read(e,Path("relay")/(name+"-engineering.json"),enc.PILOT))
    gates=np.asarray(pilot["gates"],"<f4")
    data=t.arrays(e,name+"-writes",rec["writes"])
    v,keys,first=(data[k] for k in ("values","keys","first"))
    c.need(v.shape==(pr.N,3,32) and np.isfinite(v).all() and keys.shape==(pr.N,2,16)
           and first.shape==(pr.N,) and set(first)=={0,1},"writes")
    att=api.Attempt(rig,name+"-memory",controller)
    log=[]
    rig.open_archive()
    maxima=np.zeros(4)
    responses=[]
    traces=[]
    checks=[]
    with tap.worker(api,rig,log) as run:
        for i,((x,y),order,values) in enumerate(zip(keys,first,v,strict=True)):
            for cell in range(4):
                for swap in (0,1):
                    k,idx,q=pr.schedule(x,y,order,cell,swap)
                    ops=tap.program(k,values[idx],q)
                    out,err,trace=witness(ops,run(ops),gates)
                    c.need(out.shape==(2,16,35),"read count")
                    responses.append(out)
                    traces.append(np.frombuffer(trace,"u1"))
                    maxima=np.maximum(maxima,err)
                    if i%24==0 and cell==3 and not swap:
                        off=ops.copy()
                        off[:,2,:,:32]=0
                        blank,err,vtrace=witness(off,run(off),gates)
                        maxima=np.maximum(maxima,err)
                        c.need(not np.any(blank[:,:,:32]) and
                               np.array_equal(blank[:,:,32:],out[:,:,32:]),"zero payload")
                        noquery=ops.copy()
                        noquery[:,0]=0
                        empty,err,qtrace=witness(noquery,run(noquery),gates)
                        maxima=np.maximum(maxima,err)
                        c.need(empty.size==0 and qtrace==trace,"query isolation")
                        checks.append([i,vtrace.hex(),qtrace.hex()])
            if i%8==0:
                print("address frame",i,flush=True)
    archive=rig.close_archive()
    taps=np.stack(responses).reshape(pr.N,4,2,2,16,35)
    c.need(np.array_equal(taps[:,:,0,:,:,32:],taps[:,:,1,:,:,32:]),"write tags depend on content")
    att.finish(encode=encoded,port=enc.PORT,worker=tap.TAP,protocol=enc.PROTOCOL,io=log,
               archive=archive,masked=protected,checks=checks,maxima=maxima.tolist(),
               passed=bool(np.max(maxima)<2.e-5),frames=pr.N,
               reads=u.store(api,rig,name+"-reads",taps=taps,keys=keys,first=first,
                             gates=gates,states=np.stack(traces)))


if __name__=="__main__":
    main(*sys.argv[1:])
