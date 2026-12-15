"""Locked, retrospective MPNet counterfactuals. No token, guest, or new sender."""
import hashlib
import json
import math
from pathlib import Path
import sys
from types import ModuleType

import numpy as np

ID = "neo-jtrace-20261215"
RUNTIME = "4f9a34547ba56966eb80b1649f5a653d4ec4409b66aed37ba7e6d263843961fb"
STUDY = "6ef319a4fd7a527a88343dab0bd7fe5660c7628dbf1e1bcc400fbdc517d8b158"
CAL = "395b18e6a1295a83805655f658e6ebcfff6a0275efb13269bb83b9ea3b700600"
SOURCES = {"shift":"5c7ddfc760c7dcbce7755a374acd753acada03b7e40bd117fd47dbf0772ed19b",
           "replica":"1e0626b53139d82a4690ff338bf9fca6e76595f1e37f90a8751b6923f8ac5e6b"}
STAGES = ("dense","rank","operands","first","live")


def need(test,label):
    if not test:
        raise ValueError(label)


def read(path,h):
    data = path.read_bytes()
    need(not path.is_symlink() and hashlib.sha256(data).hexdigest()==h,"identity")
    return data


def controls(a,b):
    need(a.shape==b.shape and a.ndim==2 and np.isfinite([a,b]).all(),"panel")
    different = np.sign(a)!=np.sign(b)
    cases = [tuple(map(int,row)) for row in np.argwhere(different)]
    matches = []
    for i,k in cases:
        valid = [j for j in range(len(a)) if not different[j,k] and (j,k) not in matches]
        j = min(valid,key=lambda j:(abs(abs(a[j,k])-abs(a[i,k])),j))
        matches.append((j,k))
    return cases,matches


def pathway(w,x,params):
    """Decompose transmitted projection while retaining each original scale group."""
    design = np.column_stack((x,np.ones(len(x))))
    a,b = params["Da"],params["Db"]
    data = {"dense":design@params["Ddense"],"rank":(design@a)@b}
    aw,ea = w.fixed(a.T)
    bw,eb = w.fixed(b.T)
    right = np.ldexp(bw.astype(float),eb)
    stages = [[],[],[]]
    for start in range(0,len(design),8):
        v,ev = w.fixed(design[start:start+8])
        for row in v:
            h = aw.astype("int64")@row.astype("int64")
            z,sa = w.collapse(row,aw)
            y,sb = w.collapse(z,bw)
            stages[0].append(right@np.ldexp(h.astype(float),ev+ea))
            stages[1].append(right@np.ldexp(z.astype(float),ev+ea+sa))
            stages[2].append(np.ldexp(y.astype(float),ev+ea+eb+sa+sb))
    data.update(zip(STAGES[2:],map(np.stack,stages),strict=True))
    return data


def features(state):
    return (state[::2,1].astype(float)-state[1::2,1].astype(float))*.5


def magnitude(x):
    return np.linalg.norm(x,axis=-1)


def higher(w,pair,start=None):
    # Same 12-block architecture, float64 accumulation throughout.
    def scale(x,name):
        t = x-x.mean(-1,keepdims=True)
        return t/np.sqrt((t*t).mean(-1,keepdims=True)+1.e-5)*w[name+".weight"]+w[name+".bias"]
    def affine(x,name):
        return np.einsum("...j,kj->...k",x,w[name+".weight"],dtype=np.float64)+w[name+".bias"]
    if start is None:
        x = scale(pair.astype(float)+w["embeddings.position_embeddings.weight"][2:4],
                  "embeddings.LayerNorm")
    else:
        x = pair.astype(float)
    bias = w["encoder.relative_attention_bias.weight"][[[0,17],[1,0]]].transpose(2,0,1)
    for level in range(start or 0,12):
        prefix = "encoder.layer."+str(level)+"."
        key = prefix+"attention.attn."
        q,k,v = [affine(x,key+c).reshape(len(x),2,12,64).transpose(0,2,1,3) for c in "qkv"]
        logits = (q@k.swapaxes(-1,-2))/8+bias
        ex = np.exp(logits-logits.max(-1,keepdims=True))
        mix = (ex/ex.sum(-1,keepdims=True)@v).transpose(0,2,1,3).reshape(x.shape)
        y = scale(x+affine(mix,key+"o"),prefix+"attention.LayerNorm")
        mid = affine(y,prefix+"intermediate.dense")
        cdf = np.fromiter(map(math.erfc,(-mid/math.sqrt(2)).flat),float,count=mid.size)
        x = scale(y+affine(mid*.5*cdf.reshape(mid.shape),prefix+"output.dense"),prefix+"output.LayerNorm")
    need(x.dtype==np.float64 and np.isfinite(x).all(),"double")
    return x


def diagnose(cam,coef,paths,q,nflip,room):
    query = cam.sensor(1.5*q)
    def inputs(obj):
        return np.stack((np.repeat(obj.astype("<f4"),2,axis=0),
                         np.stack((query,-query),axis=1).reshape(-1,768)),axis=1)
    n = len(q)
    net = cam.net
    # The two opposite orientations of each item stay adjacent.
    traces,trajectory,hybrid = {},{},{}
    for name in STAGES:
        room()
        x = inputs(paths[name])
        state = net.embed(cam.w,x)
        keep = name in ("dense","live")
        if keep:
            history = [state.copy()]
        for i in range(12):
            state = net.blocks(cam.w,state,i,i+1)
            if keep:
                history.append(state.copy())
        f = features(state)
        score = f@coef
        need(score.shape==(n,) and np.isfinite(score).all(),"scores")
        traces[name] = dict(score=score.tolist())
        if keep:
            trajectory[name] = history
            high = higher(cam.w,x)
            error = max(float(abs(net.independent(cam.w,x[j])-high[j]).max()) for j in (0,1))
            need(error < 1e-8,"FP64 check")
            ref = features(high)
            traces[name].update(double=(ref@coef).tolist(),
                last_round=(features(high.astype("<f4"))@coef).tolist(),
                feature_norm=magnitude(f).tolist(),query_norm=magnitude(state[::2,1]).tolist(),
                double_feature_norm=magnitude(ref).tolist(),reference_error=error)
            if nflip:
                hybrid[name] = {str(i):(features(higher(cam.w,history[i][:2*nflip],i))@coef).tolist()
                                for i in (4,8,11)}
        print("measured",name,n,flush=True)
    stages=[]
    for a,b in zip(trajectory["dense"],trajectory["live"],strict=True):
        stages.append(dict(object_l2=magnitude((b[:,0]-a[:,0]).reshape(n,-1)).tolist(),
                           query_l2=magnitude((b[:,1]-a[:,1]).reshape(n,-1)).tolist(),
                           feature_l2=magnitude(features(b)-features(a)).tolist()))
    return dict(traces=traces,suffix=hybrid,layers=stages,
                affine_delta=[abs(paths[u]-paths[v]).max(1).tolist() for u,v in zip(STAGES,STAGES[1:])])


def main(mode,controller):
    api=ModuleType("runtime")
    path=Path("bin")/("g-runtime-"+RUNTIME[:14])
    exec(compile(read(path,RUNTIME),str(path),"exec"),api.__dict__)
    need(mode=="diagnose" and api.pin("g-mp_trace",controller).resolve()==Path(__file__).resolve(),"entry")
    s=api.load("g-study",STUDY)
    rig=api.Rig()
    params,meta=s.parameters(api,CAL)
    c,w=rig.session.c,rig.session.w
    attempt=api.Attempt(rig,ID,controller)
    cam=s.Camera(api,rig,"D")
    coef=params["Dw"]
    need(meta["checks"]["D"]["readout"]==c.digest(coef) and
         meta["checks"]["D"]["model"]==cam.sha,"MPNet identity")
    panels={}
    for name in ("calibration",*SOURCES):
        if name=="calibration":
            _,hidden=rig.session.pr.public()
            z=(hidden[:16,1].astype(float)-params["center"]).astype("<f4")
            shared=(z.astype(float)@params["basis"])@params["emit"]
            q=np.eye(16)[np.arange(16)%8]
            paths=pathway(w,shared,params)
            panels[name]=diagnose(cam,coef,paths,q,0,rig.room)
            continue
        source=Path("relay")/(s.ID+"-"+name+"-receiver.json")
        r=json.loads(read(source,SOURCES[name]))
        scores=r["scores"]["D"]
        dense,live=[np.array(scores[k]) for k in ("dense","live")]
        cases,matches=controls(dense,live)
        need(len(cases)==(11 if name=="shift" else 5),"cohort")
        shared=np.frombuffer(api.pin("g-j_channel",r["wire"]).read_bytes(),"<f8").reshape(128,32)
        queries=np.frombuffer(api.pin("g-j_queries",r["query"]).read_bytes(),"<f8").reshape(128,2,16)
        paths=pathway(w,shared,params)
        for tag in ("dense","live"):
            need(c.digest(np.repeat(paths[tag].astype("<f4"),2,axis=0))==
                 r["details"]["D"]["received"][tag],"original bytes")
        i,k=map(list,zip(*(cases+matches)))
        out=diagnose(cam,coef,{tag:v[i] for tag,v in paths.items()},queries[i,k],len(cases),rig.room)
        panels[name]=dict(out,cases=cases,matches=matches)
    attempt.finish(runtime=RUNTIME,study=STUDY,calibration=CAL,sources=SOURCES,
                   model=cam.sha,panels=panels,coefficients={k:float(magnitude(params[k+"w"])) for k in "BCD"})


if __name__=="__main__":
    main(*sys.argv[1:])
