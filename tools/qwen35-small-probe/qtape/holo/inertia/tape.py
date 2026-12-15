"""OP162. Measured activation replacement plus an independent bivector oracle."""
import hashlib
import json
from pathlib import Path
import runpy
import struct
import sys
from types import SimpleNamespace
import numpy as np

GROUP="37453a67e8fa6c50ac83e062770887643f6694eb9451cea7089f2dc3b3939c3b"
GUEST="a4fc5e6151ae1aa8a66a21fa2672e081f8e62dc6fa348f4f3f617bdd88da16f6"
MODES=((0,17),(0,0xdeadbeef),(1,17),(2,17))


def attach(api,rig):
    rig.register()
    rig.guest=str(api.pin("g-motionguest",GUEST))
    index,_=rig.call(42,b"",17,42)
    last=dict(op=162,name="NEO_Q38",lo=0,hi=1535,sc=1536,br=0,bw=0,cp=0,receipt_op=162,
              payload_sha256=True,full_tape=True)
    api.need(index["modules"]==rig.registry["modules"]+[last] and
             index["n_registered_modules"]==61,"Q38 registry")
    return api.sha(api.encode(index["modules"]))


def geometry(rows):
    def scale(x,y):
        angle=np.arccos(np.clip(x@y,-1.,1.))
        if angle>np.pi-1.e-6:
            raise ValueError("antipodal")
        return 1./np.sinc(angle/np.pi)
    a,b,c=rows.astype(float)/np.linalg.norm(rows.astype(float),axis=-1,keepdims=True)
    u,v=scale(a,b)*a,scale(b,c)*c
    x=np.rint(np.stack([b,u,v])*2**20)
    if not np.isfinite(x).all() or abs(x).max()>=2**28:
        raise ValueError("geometry range")
    # Independent arbitrary-precision exterior products, subtract after reconstruction.
    y,z,r=x.astype(object)
    def outer(h,k):
        m=np.outer(h.astype(object),k.astype(object))
        return (m-m.T)[np.triu_indices(32,1)]
    yi,zi,ri=[[int(n) for n in t] for t in (y,z,r)]
    ref=np.array([yi[i]*ri[j]-yi[j]*ri[i]-zi[i]*yi[j]+zi[j]*yi[i]
                  for i in range(32) for j in range(i+1,32)],"<i8")
    exact=np.array(outer(b,v)-outer(u,b),float)
    err=np.linalg.norm(ref/2**40-exact)
    limit=np.sqrt(32)*2**-21*(np.linalg.norm(u+v)+2*np.linalg.norm(x[0]/2**20))+1e-12
    if not err<=limit:
        raise ValueError("rounding bound")
    return x.astype("<i4"),ref,dict(norm=float(np.linalg.norm(exact)),error=float(err),
                                    bound=float(limit),words=hashlib.sha256(ref.tobytes()).hexdigest())


def packet(group,base,pulse,q,mode):
    cols=np.array(group,dtype="<u4")
    if (cols.shape!=(192,) or np.any(cols[1:]<=cols[:-1]) or cols[-1]>=6144 or
        base.shape!=pulse.shape or base.shape!=(8,6144) or base.dtype!=np.dtype("<f4") or
        pulse.dtype!=base.dtype or q.shape!=(3,32) or q.dtype!=np.dtype("<i4")):
        raise ValueError("packet dimensions")
    return (struct.pack("<8I",0x3833514e,1,mode,8,6144,192,32,20)+cols.tobytes()+
            base.tobytes()+pulse.tobytes()+q.tobytes())


def boot(api,rig,group,base,pulse,geo,mode,seed,damage=0):
    q,ref,meta=geo
    data=packet(group,base,pulse,q,mode)
    if damage==2:
        data=data[:36]+data[32:36]+data[40:]
    if damage==3:
        data=data[:-4]+struct.pack("<i",2**28)
    msg,pin=rig.call(162,data,seed,162)
    rec=dict(mode=mode,seed=seed,tape=msg["sha_tape_before"],after=msg["sha_tape_after"],
             error=msg["error"],packet=pin,size=len(data)+64,receipt=api.sha(api.encode(msg)))
    api.need(msg["error"]==(damage or (7 if mode==2 else 0)),"fault response")
    if msg["error"]:
        api.need("delta" not in msg and "wedge" not in msg,"fail closed")
        return rec,None
    delta=np.frombuffer(bytes.fromhex(msg["delta"]),"<u4").reshape(8,192)
    wedge=bytes.fromhex(msg["wedge"])
    api.need(wedge==(bytes(ref.nbytes) if mode else ref.tobytes()),"496 signed components")
    active=base.copy()
    active.view("<u4")[:,group]^=delta
    oracle=base.copy()
    if not mode:
        oracle[:,group]=pulse[:,group]
    api.need(active.tobytes()==oracle.tobytes() and bool(delta.any())==(mode==0),"activation")
    rec.update(delta=api.sha(delta.tobytes()),wedge=api.sha(wedge))
    return rec,active


def smoke(api,rig):
    rng=np.random.default_rng(3817)
    a,b=rng.normal(size=(2,8,6144)).astype("<f4")
    g=geometry(rng.normal(size=(3,32)))
    ids=list(range(0,6144,32))
    for mode,seed,damage in [(*m,0) for m in MODES]+[(0,17,2),(0,17,3)]:
        rec,_=boot(api,rig,ids,a,b,g,mode,seed,damage)
        print(rec["error"],rec["receipt"])
    print(rig.accounting())


def main(role,controller,*pins):
    path=Path("bin")/("g-motiongroup-"+GROUP[:14])
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=GROUP:
        raise ValueError("mechanism")
    m=SimpleNamespace(**runpy.run_path(str(path)))
    c=m.load()
    api,rig,run,a,tr,t,e,d=c.boot()
    c.need(api.pin("g-motiontape",controller).resolve()==Path(__file__).resolve(),"entry")
    registry=attach(api,rig)
    if role=="smoke":
        smoke(api,rig)
        return
    c.need(role=="tape","role")
    a.masked([a.MASK[0],"bin/g-mpnet-"+a.MP[:14]])
    att=api.Attempt(rig,c.ID+"-tape",controller)
    qsha,mechanism=pins
    q,native,x=m.inputs(c,t,e,api,qsha)
    j=t.arrays(e,c.ID+"-qwire",q["wire"])["j"].reshape(120,5,8,32)
    record=json.loads(t.read(e,c.ROOT/(c.ID+"-community.json"),mechanism))
    group=json.loads(t.read(e,c.ROOT/(c.ID+"-groups.json"),record["groups"]))
    c.need(record["controller"]==GROUP and qsha==record["qwen"]==group["qwen"],"community pins")
    ids=group["groups"][0]
    log=[]; rows=[]
    rig.open_archive()
    with c.worker(api,rig,True,log) as f:
        for k in (0,1,24,25):
            i=m.frames(x)[k]
            check=record["rows"][k]
            c.need(check["i"]==i and check["arms"]["clean"]["final_state"]!=
                   check["arms"]["keep"]["final_state"],"live contrast")
            base,pulse=native["act"][i,:2]
            sensor=rig.session.c.sensor(x[i,0],"A")
            geo=geometry(j[i,1,2:5])
            arms=[]
            for mode,seed in MODES:
                arm,active=boot(api,rig,ids,base,pulse,geo,mode,seed)
                if active is not None:
                    downstream=m.evidence(c,f(sensor,active))
                    c.need(downstream==check["arms"]["clean" if mode else "keep"],"state parity")
                    arm["downstream"]=downstream
                arms.append(arm)
            rows.append(dict(i=i,geometry=geo[2],arms=arms))
            print("tape",k)
    att.finish(qwen=qsha,mechanism=mechanism,module=GUEST,registry=registry,
               io=log,rows=rows,archive=rig.close_archive())


if __name__=="__main__":
    main(*sys.argv[1:])
