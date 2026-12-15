"""Fresh public pairing only. The frozen receiver is inaccessible in this role."""
import hashlib
import math
from pathlib import Path
import sys
from types import ModuleType

import numpy as np

ID = "neo-jdonor-20261215"
PUBLIC = 2048
N = 1024
TRIAL = "0944df00d31707def3d525ca55cbbc0cc9e905e060537e79e5783c005ac3a202"
FIT = "dc932b303ced226eab00365faada8a7932bbff413764f1f6cbbbf4199f03ada5"
PACKAGE = "158be5eb943f82954065e78f01caae4a08cf984717e7a26a6a601af91d1c2ed1"
DECODER = "308b23f8f72c5b5afb229f2567cb61df5a2196d131979521418d059b24816ebd"
MP = "78c0197b6159d92658e319bc1d72e4c73a9a03dd03815e70e555c5ef05615658"
MASK = ("relay/neo-janchors-20261215-fit.npz","relay/neo-janchors-20261215.npz")


def need(ok,label):
    if not ok:
        raise ValueError(label)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def digest(x):
    return sha(np.asarray(x).tobytes())


def hashes(p):
    return {k:digest(v) for k,v in p.items()}


def boot():
    path = Path("bin")/("g-trial-"+TRIAL[:14])
    raw = path.read_bytes()
    need(not path.is_symlink() and sha(raw)==TRIAL,"trial")
    tr = ModuleType("trial")
    exec(compile(raw,str(path),"exec"),tr.__dict__)
    return tr,*tr.boot()


def masked(paths):
    for name in paths:
        try:
            with Path(name).open("rb") as f:
                f.read(1)
        except PermissionError:
            continue
        raise ValueError("unmasked "+name)


def anchors():
    rng = np.random.default_rng(744119)
    x = rng.standard_normal((PUBLIC,16))
    x[::2,:8] = rng.uniform(-1.8,1.8,(PUBLIC//2,8))
    x[:,8:] *= rng.uniform(.18,1.1,(PUBLIC,1))
    return x/np.linalg.norm(x,axis=1,keepdims=True)


def prefix(w,x,layers=4):
    """One attention position makes the softmax a scalar identity."""
    def norm(v,k):
        z = v-v.mean(1,keepdims=True)
        return z/np.sqrt((z*z).mean(1,keepdims=True)+1.e-5)*w[k+".weight"]+w[k+".bias"]
    def affine(v,k):
        return np.einsum("ij,kj->ik",v,w[k+".weight"],dtype=np.float64)+w[k+".bias"]
    h = norm(x.astype(float)+w["embeddings.position_embeddings.weight"][2],"embeddings.LayerNorm")
    for i in range(layers):
        p = f"encoder.layer.{i}."
        k = p+"attention.attn."
        h = norm(h+affine(affine(h,k+"v"),k+"o"),p+"attention.LayerNorm")
        v = affine(h,p+"intermediate.dense")
        cdf = np.fromiter(map(math.erfc,(-v/math.sqrt(2)).flat),float,count=v.size).reshape(v.shape)
        h = norm(h+affine(.5*v*cdf,p+"output.dense"),p+"output.LayerNorm")
    need(h.dtype==np.float64 and np.isfinite(h).all(),"numerics")
    return h


def reference(w,inputs):
    """Rowwise BLAS and erf, including explicit singleton attention per head."""
    def layer(x,key):
        return (x-np.mean(x))/math.sqrt(float(np.var(x))+1e-5)*w[key+".weight"]+w[key+".bias"]
    def dense(x,key):
        return w[key+".weight"]@x+w[key+".bias"]
    def row(x):
        v = layer(x.astype(float)+w["embeddings.position_embeddings.weight"][2],"embeddings.LayerNorm")
        for i in range(4):
            p = f"encoder.layer.{i}."
            k = p+"attention.attn."
            q,key,z = [dense(v,k+j).reshape(12,1,64) for j in "qkv"]
            a = (q@key.swapaxes(1,2))/8.+w["encoder.relative_attention_bias.weight"][0,:,None,None]
            prob = np.exp(a-a.max(-1,keepdims=True))
            mix = ((prob/prob.sum(-1,keepdims=True))@z).ravel()
            v = layer(v+dense(mix,k+"o"),p+"attention.LayerNorm")
            mid = dense(v,p+"intermediate.dense")
            g = np.array([t*.5*(1+math.erf(t/math.sqrt(2))) for t in mid])
            v = layer(v+dense(g,p+"output.dense"),p+"output.LayerNorm")
        return v
    return np.stack([row(x) for x in inputs])


def mpnet(api,rig,study,x):
    cam = study.Camera(api,rig,"D")
    need(cam.sha==MP and cam.depth==12,"donor")
    raw = cam.sensor(x)
    probe = raw[:8]
    y = prefix(cam.w,probe)
    ref = reference(cam.w,probe)
    orig = cam.net.blocks(cam.w,cam.net.embed(cam.w,probe[:,None,:]),0,4)[:,0]
    a,b = float(abs(y-ref).max()),float(abs(y-orig).max())
    need(a<1e-9 and b<.001,"prefix references")
    rows = []
    for i in range(0,len(x),128):
        rig.room()
        print("MPNet",i,len(x))
        rows.append(prefix(cam.w,raw[i:i+128]))
    h = np.vstack(rows)
    need(abs(y-h[:8]).max()<1e-10 and len(np.unique(h,axis=0))==len(h),"MPNet rows")
    return raw,h,dict(model=cam.sha,hidden=digest(h),raw=digest(raw),ref64=a,ref32=b,rows=len(x))


def qwen(api,e,rig,study,x):
    params,_ = study.parameters(api,e.CAL)
    old,ref = rig.session.pr.public()
    slots = np.r_[0:8,-8:0]
    h,meta = e.capture(api,rig,x,(old[slots],ref[slots,1]))
    z = e.center(h,params)
    j = e.project(rig.session.w,z,params)
    err = rig.session.errors(j,(z.astype(float)@params["basis"])@params["emit"])
    need(err["max"]<2e-5 and len(np.unique(j,axis=0))==len(x),"Qwen message")
    return j,dict(capture=meta,j=digest(j),error=err)


def principal(x,k):
    values,axes = np.linalg.eigh(x.T@x)
    need(values[-k]>values[-1]*1e-12 and values[-k]>0,"rank")
    basis = axes[:,-k:][:,::-1].copy()
    basis *= np.sign(basis[np.argmax(np.abs(basis),axis=0),np.arange(k)])
    return basis


def rotate(z,target):
    need(len(z)==len(target) and z.shape[1]<=target.shape[1],"paired rows")
    u,s,v = np.linalg.svd(z.T@target,full_matrices=False)
    r = u@v
    ortho = float(abs(r@r.T-np.eye(len(r))).max())
    gap = float(abs(np.sum((z@r)*target)-s.sum())/max(1.,s.sum()))
    need(ortho<1e-10 and gap<1e-10,"rotation")
    return r,dict(rank=len(r),orthogonality=ortho,trace_gap=gap,singular=s.tolist())


def align(hidden,j,k):
    """Only paired states enter the transform. No object labels or receiver outputs."""
    center = hidden.mean(0)
    x = hidden-center
    y = j-j.mean(0)
    a = principal(x,k)
    z = x@a
    gain = np.linalg.norm(y)/np.linalg.norm(z)
    r,cert = rotate(z,y)
    right = r*gain
    error = float(abs(np.linalg.norm(z@right)/np.linalg.norm(y)-1))
    need(error<1e-10 and np.isfinite(gain),"radius")
    cert.update(gain=float(gain),radius_error=error)
    return dict(center=center,basis=a,emit=right,mean=j.mean(0),gain=np.array(gain)),cert


def controls(h,raw,x,j,p):
    scores = (h-p["center"])@p["basis"]
    bad,cert = rotate(scores,np.roll(j-j.mean(0),127,axis=0))
    camera,camera_cert = align(raw.astype(float),j,16)
    # Only the direct comparator uses supervised targets.
    design = np.column_stack((scores,np.ones(len(h))))
    direct,_,rank,_ = np.linalg.lstsq(design,x,rcond=None)
    bank = np.random.default_rng(169730).normal(0,.04,(16,768))
    inverse = np.linalg.pinv(bank)
    need(rank==33 and abs(bank@inverse-np.eye(16)).max()<1.e-12,"control rank")
    return dict(bad=bad*p["gain"],direct=direct,inverse=inverse,
                raw_center=camera["center"],raw_basis=camera["basis"],raw_emit=camera["emit"]),dict(
                wrong_pair=cert,raw=camera_cert,rank=int(rank))


def main(mode,controller):
    tr,t,e,api,d = boot()
    need(mode=="align" and api.pin("g-cross_align",controller).resolve()==Path(__file__).resolve(),"entry")
    masked(MASK)
    rig = api.Rig()
    study = api.load("g-study",e.STUDY)
    attempt = api.Attempt(rig,ID+"-alignment",controller)
    x = anchors()
    j,old = qwen(api,e,rig,study,x)
    raw,h,new = mpnet(api,rig,study,x)
    p,cert = align(h,j,32)
    primary = e.store(rig,ID+"-map",**p)
    c,comparison = controls(h,raw,x,j,p)
    control = e.store(rig,ID+"-controls",**c)
    # Reproducible public pairing for a separate fit audit on CatCAS.
    pairs = e.store(rig,ID+"-pairs",hidden=h,j=j,raw=raw)
    need(hashes(t.arrays(e,ID+"-map",primary))==hashes(p),"mapping reload")
    attempt.finish(fit=FIT,package=PACKAGE,runtime=e.RUNTIME,calibration=e.CAL,masked=list(MASK),
                   inputs=digest(x),mpnet=new,qwen=old,certificate=cert,comparison=comparison,
                   mapping=primary,controls=control,pairs=pairs,arrays=hashes(p),control_arrays=hashes(c))


if __name__=="__main__":
    main(*sys.argv[1:])
