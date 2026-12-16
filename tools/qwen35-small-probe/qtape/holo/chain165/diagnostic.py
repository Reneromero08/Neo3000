"""Post-opening decomposition of OP165. Keep the failing preregistered scorer intact."""
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import evaluate as e
from evaluate import d,ev,p,sha,check,stats,vote,both


def analyze(exe=None):
    opening=ev.read(d.file("opening.json"))
    ev.seal(opening["seal"])
    rec,banks=ev.verify()
    key=bytes.fromhex(opening["key"])
    data,labels=d.sample(key)
    check(sha(d.file("design.json").read_bytes())==opening["design"] and
          d.design(key,data)==ev.read(d.file("design.json")),"key")
    rows=p.split(data)
    where,x,j=e.trace_audit(rec,banks,rows,exe)
    target,ideal,raw=e.truth(rows,labels)
    a,b,c=target.transpose(1,0,2,3)
    paths=(where==ideal).all(2)
    bits=np.rint(target*2**24).astype("<i4")
    correct=(x[:,:3,3]==bits).all(3)
    check(np.array_equal(correct,paths[:,:3]),"intended route correspondence")
    check(np.array_equal(x[:,0],x[:,3]) and np.array_equal(j[:,0],j[:,3]),"presentation")
    check(np.array_equal(x[:,0,0],x[:,1,0]) and np.array_equal(x[:,0,:3],x[:,2,:3]),"matched inputs")
    changed=(x[:,0,1]!=x[:,1,1]).any(-1)
    early=np.argwhere(changed)
    check(early.tolist()==[[11,0]],"sealed falsifier")
    # The first slot lookup cannot depend on the value. Only its returned payload can.
    check(np.array_equal(where[:,0,0],where[:,1,0]),"premature selection change")
    misses=[]
    for scene,lane in np.argwhere(~paths[:,0]):
        keys,cue,_,worlds=rows[scene]
        _,_,order,_,_=labels[scene]
        got=where[scene,0,:,lane]
        intended=ideal[scene,0,:,lane]
        s=int(np.flatnonzero(got!=intended)[0])
        h=banks["trace"]
        jm=h["j"][h["back"]].reshape(32,224,32)[scene]
        norm=jm/np.linalg.norm(jm,axis=1,keepdims=True)
        dist=((norm[:32]-norm[32+8*s+lane])**2).sum(1)
        quant=e.unit_keys(jm).astype("i8")
        qdist=((quant[:32]-quant[32+8*s+lane])**2).sum(1)
        def path(i):
            return order[where[scene,i,:,lane]].tolist()
        misses.append(dict(scene=int(scene),lane=int(lane),wanted=order[intended].tolist(),base=path(0),
                           middle=path(1),sketch=path(4),first_error=s+1,
                           float_J_first_choice=int(order[dist.argmin()]),
                           float_J_actual_and_wanted=dist[[got[s],intended[s]]].tolist(),
                           q13_actual_and_wanted=qdist[[got[s],intended[s]]].tolist()))
        if changed[scene,lane]:
            check(8<=order[got[0]]<16 and all(np.array_equal(x[scene,k,1,lane],
                  worlds[k,got[0],:16]) for k in (0,1)),"first-step dependence")
    result=dict(id=p.ID,seal=opening["seal"],registered="rejected",
                stop="same pre-intervention replies",early=early.tolist(),misses=misses,
                interpretation="post-opening decomposition, all 256 paths retained")
    heads={}
    for name,vals in banks["outputs"].items():
        ordered=vals[np.argsort(banks["order"]["order"])]
        y=ordered[:-1].reshape(32,6,8,16)
        check(np.array_equal(y[:,0],y[:,3]),"prediction invariance")
        heads[name]=dict(middle=both(y[:,0],y[:,1],a-b),order=both(y[:,0],y[:,2],a-c),
                         sketch=stats(vote(y[:,4],a-b)),disabled_g=stats(vote(y[:,5],a-b)),
                         zero=stats(vote(np.broadcast_to(ordered[-1],a.shape),a-b)))
        for k in ("middle","order"):
            heads[name][k]["threshold_only"]=heads[name][k].pop("passed")
    result["heads"]=heads
    result["raw"]={name:stats(vote(z,a-b)) for name,z in raw.items() if name not in ("middle","order")}
    for alt,name in [(b,"middle"),(c,"order")]:
        z=both(raw["base"],raw[name],a-alt)
        z.pop("passed")
        result["raw"][name]=z
    result["arms"]={}
    for i,k in enumerate(e.ARMS):
        hit=where[:,i]==ideal[:,i]
        result["arms"][k]=dict(paths=stats(paths[:,i]),per_hop=hit.sum((0,2)).tolist(),
            first_error=[int((hit[:,:s].all(1)&~hit[:,s]).sum()) for s in range(3)],
            changed_from_base=(x[:,0]!=x[:,i]).any(-1).sum((0,2)).tolist())
    result["sketch_minus_j"]=stats(paths[:,4].astype(float)-paths[:,0])
    result["checks"]=dict(words=73728,exact_coordinates_on_intended_routes=True,
                          unchanged_presentation=True,closures=192,early_failure_count=len(early),
                          archive_bytes=sum(d.file(k+".npz").stat().st_size for k in banks))
    return result


if __name__=="__main__":
    f=d.file("diagnostic.json")
    result=analyze(sys.argv[1] if len(sys.argv)>1 else None)
    if f.exists():
        check(ev.read(f)==result,"diagnostics changed")
    else:
        d.store(f,result)
    print(result["registered"],result["stop"],result["early"],result["checks"])
