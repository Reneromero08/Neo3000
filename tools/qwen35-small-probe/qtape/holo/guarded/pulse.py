"""Fresh eight-position branch interventions. Continuous inputs only, CatCAS service."""
import hashlib
import struct
from pathlib import Path
import sys
from types import ModuleType

import numpy as np

ID="neo-guarded-pulse-20261215"
SEEDS=(167407,167408)
COORD="04920f8580df730760da3469af5dcf1f10db14fc8491709efd00d6fe036e2c80"
INDEPENDENT="7fd60d77ba8b91cd39acdd8cef2af29927b32b771159db4a3203dbe7aed0a003"
ARMS=("A","B","reseed","repair")
CROSSED={"A_by_B":("A","B"),"B_by_A":("B","A")}


def rows(camera):
    if camera.shape!=(9,1024) or not np.isfinite(camera).all():
        raise ValueError("camera shape")
    a=camera[:8].copy()
    b=a.copy()
    b[3]=camera[8]
    return {"A":a,"B":b}


def packet_hash(x,weights,kernel,repair,seed):
    # Reconstruct the byte envelope separately from the guest transport.
    body=struct.pack("<8I",0x3148434e,1,8,6144,4 if repair else 0,7,1024,0)
    body+=x.tobytes()+weights+kernel
    return hashlib.sha256(struct.pack("<8s4I32s2I",b"HOLO140\0",1,161,0,len(body),
                          hashlib.sha256(body).digest(),seed,0)+body).hexdigest()


def main(mode,controller):
    api=ModuleType("coordinate_wrapper")
    path=Path("bin")/("g-coordinates-"+COORD[:14])
    raw=path.read_bytes()
    if path.is_symlink() or hashlib.sha256(raw).hexdigest()!=COORD:
        raise ValueError("coordinate driver")
    exec(compile(raw,str(path),"exec"),api.__dict__)
    cfg=api
    api=cfg.runtime()
    api.need(mode=="pulse" and api.pin("g-pulse",controller).resolve()==Path(__file__).resolve(),
             "controller")
    n=api.load("g-neural_chain",cfg.DRIVER)
    p=api.load("g-pipeline",n.PIPE)
    witness=api.load("g-replay_chain",INDEPENDENT)
    ext=api.load("g-external",p.EXTERNAL)
    rig=api.Rig()
    c,f=rig.session.c,rig.session.f
    registry=p.attach(api,rig)
    rig.worker=str(api.pin("g-worker",cfg.WORKER))
    case=api.Attempt(rig,ID,controller)
    case.record.update(guest=p.CHAIN,base_guest=api.MIXED)
    rig.open_archive()
    meta=ext.metadata(rig.reader)
    weights=ext.tensor(api,rig.reader,meta,b"blk.0.attn_qkv.weight",(1024,6144),30,6144*2048)
    kernel=ext.tensor(api,rig.reader,meta,b"blk.0.ssm_conv1d.weight",(4,6144),0,6144*16)
    w=np.frombuffer(weights,"<u2").reshape(6144,1024)
    k=np.frombuffer(kernel,"<f4").reshape(6144,4)
    payload,panels,io=[],[],[]
    for seed in SEEDS:
        x=rows(c.sensor(c.objects(np.random.default_rng(seed),9),"A"))
        norm={s:ext.normalize(api,rig.reader,meta,a) for s,a in x.items()}
        bf={s:f.bf16(a) for s,a in norm.items()}
        arms,values={},{}
        for name in ARMS:
            origin="B" if name=="B" else "A"
            arm,terminal=p.run(api,rig,bf[origin],w,k,"guarded" if name=="repair" else "live",
                               0xdeadbeef if name=="reseed" else 17)
            api.need(arm["packet"]==packet_hash(bf[origin],weights,kernel,
                                               name=="repair",arm["seed"]),"packet")
            arms[name]=dict(arm,origin=origin,activation_rows=n.tracking(c,terminal))
            values[name]=terminal
        payload.append((x,norm,bf,values))
        panels.append(dict(seed=seed,inputs={s:n.tracking(c,a) for s,a in x.items()},
                           norm={s:c.digest(a) for s,a in norm.items()},arms=arms))
    with n.worker(api,rig,True,io) as inject:
        for panel,(x,_,_,values) in zip(panels,payload,strict=True):
            def read(source,signal):
                tapped,received,hidden=inject(source,signal)
                api.need(signal.tobytes()==received.tobytes(),"activation")
                return dict(source=c.digest(source),signal=c.digest(received),
                            norm=c.digest(tapped),hidden=n.tracking(c,hidden))
            panel["paths"]={name:read(x[a["origin"]],values[name]) for name,a in panel["arms"].items()}
            for name,(host,signal) in CROSSED.items():
                panel["paths"][name]=read(x[host],values[signal])
            panel["reset"]=[read(x["A"][-1:],values[s][-1:]) for s in ("A","B")]
    seal=api.encode(dict(id=ID,controller=controller,worker=cfg.WORKER,image=p.CHAIN,
                         archive=rig.api.PACKED,registry=registry,panels=panels,
                         tensors=[api.sha(weights),api.sha(kernel)]))+b"\n"
    lock=Path("relay")/(ID+"-predictions.json")
    rig.svc["durable_write"](lock,seal)
    api.need(lock.read_bytes()==seal,"seal")
    print("sealed before native",api.sha(seal),flush=True)

    truth=[]
    with n.worker(api,rig,False,io) as native:
        probes=np.random.default_rng(120815).normal(0,.02,(6,1024)).astype("<f4")
        api.need(c.digest(np.vstack([native(v[None,:])[-1] for v in probes]))==c.REF,"probe")
        for panel,(x,norm,bf,values) in zip(panels,payload,strict=True):
            gold={}
            for s in ("A","B"):
                pre,q,conv,a,hidden=native(x[s])
                oracle=witness.reference(bf[s],w,k,"live")
                stages=[q,conv,a]
                gold[s]=dict(norm=ext.compare(c,norm[s],pre),hidden=n.tracking(c,hidden),
                             rows=[n.tracking(c,t) for t in stages],
                             digests=[p.stage(t) for t in stages],
                             independent=[witness.stage(t) for t in oracle],
                             words=[ext.compare(c,u,v) for u,v in zip(oracle,stages,strict=True)],
                             terminal={name:ext.compare(c,value,a) for name,value in values.items()
                                       if panel["arms"][name]["origin"]==s})
            truth.append(gold)
            print("measured",panel["seed"],flush=True)
    api.need(lock.read_bytes()==seal,"prediction changed")
    case.finish(coordinates=COORD,independent=INDEPENDENT,driver=cfg.DRIVER,pipeline=n.PIPE,
                runtime=cfg.RUNTIME,model=rig.close_archive(),predictions=api.sha(seal),
                registry=registry,truth=truth,io=io)


if __name__=="__main__":
    main(*sys.argv[1:])
