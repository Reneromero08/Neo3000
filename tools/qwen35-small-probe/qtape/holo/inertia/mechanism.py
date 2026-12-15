"""Bounded discovery, then clean-input interventions in the native GDN."""
import hashlib
import json
from pathlib import Path
import runpy
import sys
import numpy as np

TRANSFER="34277ced93e58c2ee08b9be7e211ed6f94865e19d182cd370507c39cb76460a3"
ARMS=("clean","whole","omit","keep","matched","random")


def load():
    path=Path("bin")/("g-motiontransfer-"+TRANSFER[:14])
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=TRANSFER:
        raise ValueError("transfer")
    return runpy.run_path(str(path))["get_capture"]()


def frames(x):
    ids=[]
    for start in (24,72):
        seen={}
        for i in range(start,start+48):
            seen.setdefault(x[i,0,3].tobytes(),[]).append(i)
        if len(seen)!=24 or not all(len(z)==2 for z in seen.values()):
            raise ValueError("crossings")
        ids.extend(z[0] for z in seen.values())
    return ids


def select(profile):
    scale=np.sqrt((profile**2).mean(0))
    p=profile/np.maximum(np.linalg.norm(profile,axis=0),1e-30)
    chosen=[]; matched=[]; random=[]; seeds=[]; similarity=[]
    rng=np.random.default_rng(380017)
    for start in range(0,6144,2048):
        idx=np.arange(start,start+2048)
        seed=int(idx[scale[idx].argmax()])
        sim=p[:,seed]@p[:,idx]
        other=idx[np.argsort(-sim,kind="stable")]
        group=np.r_[seed,other[other!=seed][:63]]
        seeds.append(seed)
        chosen.extend(group.tolist())
        similarity.append(float(sim[group[1:]-start].mean()))
        live=np.ones(2048,bool)
        live[group-start]=False
        for j in group[np.argsort(-scale[group],kind="stable")]:
            z=np.where(live,abs(scale[idx]-scale[j]),np.inf).argmin()
            live[z]=False
            matched.append(int(idx[z]))
        random.extend(rng.choice(idx[live],64,replace=False).tolist())
    groups=[sorted(a) for a in (chosen,matched,random)]
    energy=[float((scale[g]**2).sum()/(scale**2).sum()) for g in groups]
    return dict(groups=groups,seeds=seeds,cosines=similarity,energy=energy)


def discover(act):
    if act.shape!=(24,5,8,6144):
        raise ValueError("discovery only")
    z=act[:,:,3:7].astype(float)
    p=abs(z[:,1:]-z[:,:1]).reshape(-1,6144)
    rec=select(p)
    # Fixed 1% multiplicative perturbation. Diagnostic only, never changes the intervention.
    jitter=np.random.default_rng(380018).normal(1,.01,p.shape)
    noisy=select(p*jitter)
    rec.update(noise_overlap=len(set(rec["groups"][0])&set(noisy["groups"][0])),
               discovery=hashlib.sha256(act.tobytes()).hexdigest())
    return rec


def patches(clean,pulse,groups):
    keep,matched,random=groups
    yield clean
    yield pulse
    omit=pulse.copy()
    omit[:,keep]=clean[:,keep]
    yield omit
    for ids in (keep,matched,random):
        a=clean.copy()
        a[:,ids]=pulse[:,ids]
        yield a


def evidence(c,result):
    s,h,active=result
    return dict(state=c.digest(s),hidden=c.digest(h),signal=c.digest(active),
                final_state=c.digest(s[-1]),final_hidden=c.digest(h[-1]))


def trial(c,rig,x,native,i,groups,forward):
    sensor=rig.session.c.sensor(x[i,0],"A")
    clean,pulse=native["act"][i,:2]
    bank=[]; records={}
    for name,signal in zip(ARMS,patches(clean,pulse,groups),strict=True):
        result=forward(sensor,signal)
        s,h,_=result
        if name=="clean":
            c.need(all(c.digest(z)==tag.tobytes().hex() for z,tag in zip(s,native["states"][i]))
                   and c.digest(h)==c.digest(native["hidden"][i,0]),"clamped clean")
            prefix=c.digest(s[:3])
        c.need(c.digest(s[:3])==prefix,"prepulse")
        records[name]=evidence(c,result)
        bank.append(s[-1].astype(float))
    z=np.stack(bank)
    d=z[1:]-z[:1]
    c.need(np.linalg.norm(d[0])>0,"no whole contrast")
    return dict(i=i,arms=records,clean_norm=float(np.linalg.norm(z[0])),gram=(d@d.T).tolist())


def inputs(c,t,e,api,qsha):
    q=json.loads(t.read(e,c.ROOT/(c.ID+"-qwen.json"),qsha))
    c.need(q["worker"]==c.WORKER and q["inputs"]==c.SOURCE,"native source")
    native=t.arrays(e,c.ID+"-native",q["native"])
    return q,native,c.source(api)


def main(role,controller,qsha):
    c=load()
    api,rig,run,a,tr,t,e,d=c.boot()
    c.need(api.pin("g-motiongroup",controller).resolve()==Path(__file__).resolve(),"controller")
    a.masked([a.MASK[0],"bin/g-mpnet-"+a.MP[:14]])
    c.need(role=="community","phase")
    att=api.Attempt(rig,c.ID+"-community",controller)
    q,native,x=inputs(c,t,e,api,qsha)
    group=discover(native["act"][:24])
    tag=api.encode(dict(group,controller=controller,qwen=qsha))+b"\n"
    path=c.ROOT/(c.ID+"-groups.json")
    rig.svc["durable_write"](path,tag)
    c.need(path.read_bytes()==tag,"group pin")
    print("locked",api.sha(tag))
    log=[]; rows=[]
    rig.open_archive()
    with c.worker(api,rig,True,log) as f:
        for k,i in enumerate(frames(x)):
            rows.append(trial(c,rig,x,native,i,group["groups"],f))
            if k%6==0:
                print("frame",k)
    att.finish(qwen=qsha,worker=c.WORKER,groups=api.sha(tag),archive=rig.close_archive(),
               io=log,rows=rows,order=ARMS)


if __name__=="__main__":
    main(*sys.argv[1:])
