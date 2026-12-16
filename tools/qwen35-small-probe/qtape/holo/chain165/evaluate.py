"""Regenerate the committed draw, audit all transitions, then score paired scenes."""
import math
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import evidence as ev
from evidence import d,p,check,sha,oracle

ARMS=("base","middle","order","presentation","sketch","disabled_g")
INDEX=np.random.default_rng(165016).integers(32,size=(50000,32))


def unit_keys(x):
    z=x.astype("f8")
    return np.rint(8192*z/np.sqrt((z*z).sum(-1,keepdims=True))).astype("<i2")


def trace_audit(rec,banks,rows,exe):
    job=(*p.pilot(),banks["pilot"]["y"])
    check(len(rec["commission"]["events"])==3 and len(rec["chain"]["events"])==16,"boots")
    for fault,event in enumerate(rec["commission"]["events"]):
        pad=ev.sha256(bytes([fault])).digest()*256
        test,_=oracle.audit(17,pad,[job],fault,exe)
        check(test==event,"pilot")
    t=banks["trace"]
    x,h,j=[t[name][t["back"]].reshape(32,224,-1) for name in ("x","h","j")]
    raw=d.file("owners.bin").read_bytes()
    ids=[]
    for i,event in enumerate(rec["chain"]["events"]):
        jobs=[]
        for a in (2*i,2*i+1):
            clean,cue,change,worlds=rows[a]
            check(np.array_equal(x[a,:32],clean),"enrollment inputs")
            for arm,v in enumerate(worlds):
                selection=np.arange(32)+32*(arm+1)
                seen=x[a,selection].reshape(4,8,16)
                check(np.array_equal(seen[0],cue),"first observation")
                z=(h[a].astype("f8")@p.SKETCH if arm==4 else j[a])
                k=unit_keys(z[:32])
                if arm==3:
                    k=k[change]
                q=unit_keys(z[selection[:24]]).reshape(3,8,32)
                jobs.append((k,v,q,seen[1:]))
        predicted,indices=oracle.audit(16501+i,raw[8192*i:8192*(i+1)],jobs,0,exe)
        check(predicted==event,"message or owner digest")
        ids.extend(indices)
    return (np.array(ids).reshape(32,6,3,8),x[:,32:].reshape(32,6,4,8,16),
            j[:,32:].reshape(32,6,4,8,32))


def compact(keys,values):
    """Pack the restricted task exactly, then use only decoded rows as controls."""
    a=np.arange(16).reshape(4,4)
    actions=np.array([a,np.rot90(a),np.fliplr(a)],dtype="u1").reshape(3,16)
    match=(values[:,None,16:]==actions[None]).all(2)
    check((match.sum(1)==1).all(),"action dictionary")
    words=np.column_stack((keys,values[:,:16])).ravel()
    check(words.shape==(1024,) and np.max(abs(words.astype("i8"))) < 2**24,"restricted family")
    body=sum((int(x)&0x1ffffff)<<(25*i) for i,x in enumerate(words))
    bits=sum(int(x)<<(2*i) for i,x in enumerate(match.argmax(1)))
    blob=body.to_bytes(3200,"little")+bits.to_bytes(8,"little")+actions.tobytes()
    check(len(blob)==3256,"layout")
    k=int.from_bytes(blob[:3200],"little")
    indices=int.from_bytes(blob[3200:3208],"little")
    perm=np.frombuffer(blob[3208:],"u1").reshape(3,16)
    z=np.array([(((k>>(25*i))&0x1ffffff)^0x1000000)-0x1000000
                for i in range(1024)],dtype="<i4").reshape(32,32)
    rows=np.column_stack((z[:,16:],perm[[(indices>>(2*i))&3 for i in range(32)]]))
    check(np.array_equal(z[:,:16],keys) and np.array_equal(rows,values),"lossless raw table")
    return z[:,:16],rows


def raw_path(k,x,values,active=None):
    # Missing physical records act as the identity, including on later visits.
    transforms=np.tile(np.arange(16),(8,1))
    image=x
    for _ in range(3):
        route=oracle.lookup(k,image)
        selected=values[route].copy()
        if active is not None:
            missing=~active[route]
            selected[missing,:16]=image[missing]
            selected[missing,16:]=np.arange(16)
        image=selected[:,:16]
        transforms=np.take_along_axis(transforms,selected[:,16:],1)
    return np.take_along_axis(image,transforms,1)


def target(y,a):
    x=y.reshape(4,4)
    return (np.fliplr(np.rot90(x)) if a==0 else np.rot90(np.fliplr(x))).ravel()


def truth(rows,labels):
    values=[]
    routes=[]
    direct={k:[] for k in ("base","middle","order","no_f","no_g","no_h","f","g","h")}
    for (clean,cue,change,worlds),(endpoints,actions,order,p2,query) in zip(rows,labels,strict=True):
        delta=(worlds[0]!=worlds[1]).any(1)
        check(np.array_equal(delta,order//8==1) and np.array_equal(worlds[0,:,16:],worlds[1,:,16:])
              and np.array_equal(worlds[0,:,:16],worlds[2,:,:16]) and
              np.array_equal(worlds[0][change],worlds[3]) and np.array_equal(order[change],p2)
              and np.array_equal(worlds[0],worlds[4]),"intervention isolation")
        a,b,c=[np.stack([target(endpoints[i^(mode==1)],actions[i]^(mode==2)) for i in query])
               for mode in range(3)]
        check(np.min(np.linalg.norm(a-b,axis=1))>1.e-8 and np.min(np.linalg.norm(a-c,axis=1))>1.e-8,
              "distinct counterfactuals")
        values.append([a,b,c])
        intended=[]
        for i in range(6):
            idx=np.argsort(p2 if i==3 else order)
            last=np.full(8,24) if i==5 else 16+(query^(i==1))
            intended.append(idx[np.stack([query,8+query,last])])
        routes.append(intended)
        for i,name in enumerate(("base","middle","order")):
            k,v=compact(clean,worlds[i])
            direct[name].append(raw_path(k,cue,v))
        for name,keep in zip(("no_f","no_g","no_h","f","g","h"),[(1,2),(0,2),(0,1),(0,),(1,),(2,)],strict=True):
            direct[name].append(raw_path(clean,cue,worlds[0],np.isin(order//8,keep)))
    return np.array(values),np.array(routes),{k:np.ldexp(np.array(v).astype(float),-24) for k,v in direct.items()}


def stats(scores):
    check(scores.shape==(32,8),"independent scenes")
    means=scores.mean(1)
    return dict(points=float(scores.sum()),n=scores.size,mean=float(means.mean()),
                ci95=np.quantile(means[INDEX].mean(1),[.025,.975]).tolist())


def vote(y,diff):
    z=(y*diff).sum(-1)
    check(np.isfinite(z).all(),"votes")
    direct=np.array([math.fsum(float(a)*float(b) for a,b in zip(u,v,strict=True))
                     for u,v in zip(y.reshape(-1,16),diff.reshape(-1,16),strict=True)]).reshape(z.shape)
    score=lambda x:np.where(x>1.e-10,1.,np.where(x< -1.e-10,0.,.5))
    check(np.array_equal(score(z),score(direct)),"scalar vote")
    return score(z)


def both(y,z,diff):
    a=vote(y,diff)
    b=vote(z,-diff)
    win=(a==1)&(b==1)
    pos=int((win.sum(1)>4).sum())
    neg=int((win.sum(1)<4).sum())
    n=pos+neg
    pv=sum(math.comb(n,i) for i in range(pos,n+1))/2**n
    data=stats(win)
    return dict(base=stats(a),changed=stats(b),joint=data,positive=pos,negative=neg,tied=32-n,p=pv,
                passed=bool(data["mean"]>=.75 and data["ci95"][0]>.5 and pv<.025))


def analyze(rec,banks,rows,labels,exe=None):
    where,x,j=trace_audit(rec,banks,rows,exe)
    v,ideal,raw=truth(rows,labels)
    a,b,c=v.transpose(1,0,2,3)
    hits=where==ideal
    paths=hits.all(2)
    exact=np.rint(v*2**24).astype("<i4")
    check(np.array_equal(x[:,0,0],x[:,1,0]) and np.array_equal(x[:,0,1],x[:,1,1])
          and np.array_equal(x[:,0,:3],x[:,2,:3]),"same pre-intervention replies")
    check(np.array_equal(x[:,:3,3][paths[:,:3]],exact[paths[:,:3]]),"ordered transforms")
    presentation=np.array_equal(x[:,0],x[:,3]) and np.array_equal(j[:,0],j[:,3])
    order=np.argsort(banks["order"]["order"])
    out={}
    for head,outputs in banks["outputs"].items():
        pred=outputs[order]
        y=pred[:-1].reshape(32,6,8,16)
        presentation=bool(presentation and np.array_equal(y[:,0],y[:,3]))
        out[head]=dict(middle=both(y[:,0],y[:,1],a-b),order=both(y[:,0],y[:,2],a-c),
                       sketch=stats(vote(y[:,4],a-b)),disabled_g=stats(vote(y[:,5],a-b)),
                       constant=stats(vote(np.broadcast_to(pred[-1],a.shape),a-b)))
    out["raw"]={name:stats(vote(z,a-b)) for name,z in raw.items() if name not in ("middle","order")}
    out["raw"].update(middle=both(raw["base"],raw["middle"],a-b),order=both(raw["base"],raw["order"],a-c))
    route={k:dict(full=stats(paths[:,i]),hops=hits[:,i].sum((0,2)).tolist(),
                  first_error=[int(((~hits[:,i,s]) & hits[:,i,:s].all(1)).sum()) for s in range(3)])
           for i,k in enumerate(ARMS)}
    out["paths"]=route
    out["sketch_minus_j"]=stats(paths[:,4].astype(float)-paths[:,0])
    out["exact_q24"]={name:int((x[:,i,3]==exact[:,i]).all(-1).sum())
                      for i,name in enumerate(ARMS[:3])}
    out["changed"]={name:[int((x[:,0,s]!=x[:,i,s]).any(2).sum()) for s in range(4)]
                    for i,name in enumerate(ARMS[1:],1)}
    y=out["residual"]
    out["gates"]=dict(mechanical=presentation,middle=y["middle"]["passed"],order=y["order"]["passed"],
                      base_path=route["base"]["full"]["mean"]>=.90,disabled_g=y["disabled_g"]["mean"]<=.60)
    out["accounting"]=dict(replies=32*6*3*8,words=32*6*3*8*16,unique_images=len(banks["trace"]["x"]),
                           audit_bytes=sum(d.file(n+".npz").stat().st_size for n in banks),
                           resources={k:r["resources"] for k,r in rec.items()})
    return out


def replay(exe=None):
    opening=ev.read(d.file("opening.json"))
    ev.seal(opening["seal"])
    rec,banks=ev.verify()
    key=bytes.fromhex(opening["key"])
    data,labels=d.sample(key)
    check(sha(d.file("design.json").read_bytes())==opening["design"] and
          d.design(key,data)==ev.read(d.file("design.json")),"key")
    return dict(id=d.NAME,seal=opening["seal"],**analyze(rec,banks,p.split(data),labels,exe))


if __name__=="__main__":
    result=replay(sys.argv[1] if len(sys.argv)>1 else None)
    path=d.file("results.json")
    if path.exists():
        check(ev.read(path)==result,"results changed")
    else:
        d.store(path,result)
    print(result["gates"],result["accounting"]["words"],"words verified")
