"""CatCAS. Preserve every IEEE packet and change only native observations and coordinates."""
from pathlib import Path
import hashlib
import json
import sys
from types import ModuleType
import time
import numpy as np

ID = "neo-guarded-coordinates-20261215"
PRIOR = "f7aee81add4b033009b532099332185cc0b4dc28122785e73bc9b955a6ffff1d"
WORKER = "2759cbdf737ec714fc8308ce088c9b0ef057a8a3316a0e1117463aaf261f89cf"
RUNTIME = "4f9a34547ba56966eb80b1649f5a653d4ec4409b66aed37ba7e6d263843961fb"
DRIVER = "a5b2620cd25f32d5f14dab7a4c5df11a9c0bac8c92ced924225f0ee2f6debd08"


def runtime():
    path = Path("bin")/("g-runtime-"+RUNTIME[:14])
    raw = path.read_bytes()
    if path.is_symlink() or hashlib.sha256(raw).hexdigest()!=RUNTIME:
        raise ValueError("runtime")
    api = ModuleType("runtime")
    exec(compile(raw,str(path),"exec"),api.__dict__)
    return api


def main(mode,controller):
    api = runtime()
    api.need(mode=="coordinates" and api.pin("g-coordinates",controller).resolve()==
             Path(__file__).resolve(),"controller")
    n = api.load("g-neural_chain",DRIVER)
    p = api.load("g-pipeline",n.PIPE)
    ext = api.load("g-external",p.EXTERNAL)
    rig = api.Rig()
    base = Path("relay")/(n.ID+"-predictions.json")
    raw = base.read_bytes()
    api.need(not base.is_symlink() and api.sha(raw)==PRIOR,"prior predictions")
    old = json.loads(raw)
    reg = p.attach(api,rig)
    rig.worker = str(api.pin("g-worker",WORKER))
    api.need(reg==old["registry"] and old["image"]==p.CHAIN,"unchanged kernel")
    attempt = api.Attempt(rig,ID,controller)
    attempt.record.update(guest=p.CHAIN,base_guest=api.MIXED)
    rig.open_archive()
    c,f = rig.session.c,rig.session.f
    meta = ext.metadata(rig.reader)
    weights = ext.tensor(api,rig.reader,meta,b"blk.0.attn_qkv.weight",(1024,6144),30,6144*2048)
    kernel = ext.tensor(api,rig.reader,meta,b"blk.0.ssm_conv1d.weight",(4,6144),0,6144*16)
    api.need([api.sha(weights),api.sha(kernel)]==old["tensors"],"weights")
    w = np.frombuffer(weights,"<u2").reshape(6144,1024)
    k = np.frombuffer(kernel,"<f4").reshape(6144,4)
    payloads,panels,log = [],[],[]
    for j,seed in enumerate(n.SEEDS):
        source = c.sensor(c.objects(np.random.default_rng(seed),n.T),"A")
        pre = ext.normalize(api,rig.reader,meta,source)
        x = f.bf16(pre)
        ref = old["panels"][j]
        panel = dict(source=c.digest(source),pre=c.digest(pre),inputs=c.digest(x),seed=seed)
        api.need(all(panel[key]==ref[key] for key in panel),"input provenance")
        values,arms = {},{}
        names = list(p.MODES) if j==0 else ["live","history_off"]
        for name in names+["reseed"]:
            a,y = p.run(api,rig,x,w,k,"live" if name=="reseed" else name,
                        0xdeadbeef if name=="reseed" else 17)
            api.need(all(ref["arms"][name][key]==a[key] for key in a if key!="seconds"),
                     "packet or guest drift")
            arms[name]=a
            if y is not None:
                values[name]=y
        panels.append(dict(panel,arms=arms))
        payloads.append((source,pre,x,values))

    # No previous hidden values enter the worker. Compare digests only after sealing.
    with n.worker(api,rig,True,log) as predict:
        for panel,(source,_,_,values) in zip(panels,payloads,strict=True):
            for name,terminal in values.items():
                norm,supplied,y = predict(source,terminal)
                api.need(terminal.tobytes()==supplied.tobytes(),"supply")
                panel["arms"][name].update(hidden=n.tracking(c,y),tapped=c.digest(norm))
    path = Path("relay")/(ID+"-predictions.json")
    frozen = dict(id=ID,archive=rig.api.PACKED,controller=controller,worker=WORKER,image=p.CHAIN,
                  registry=reg,tensors=old["tensors"],panels=panels,prior=PRIOR)
    seal = api.encode(frozen)+b"\n"
    rig.svc["durable_write"](path,seal)
    api.need(path.read_bytes()==seal,"prediction seal")
    print("sealed before native",api.sha(seal),flush=True)

    activate = api.load("g-check_words",p.MATH).activation
    comparisons=[]
    with n.worker(api,rig,False,log) as native:
        probes = np.random.default_rng(120815).normal(0,.02,(6,1024)).astype("<f4")
        baseline = np.vstack([native(t[None,:])[-1] for t in probes])
        api.need(c.digest(baseline)==c.REF,"six native reset probes")
        for panel,(source,pre,x,values) in zip(panels,payloads,strict=True):
            start = time.monotonic()
            norm,q,conv,terminal,hidden = native(source)
            dt = time.monotonic()-start
            gold = n.tracking(c,hidden)
            stages = [p.stage(t) for t in (q,conv,terminal)]
            arms={}
            info = dict(native_hidden=gold,native_stages=stages,native_seconds=dt,
                        pre=ext.compare(c,pre,norm),arms=arms)
            for name,y in values.items():
                a = panel["arms"][name]
                direct = p.emulate(x,w,k,a["mode"],a["lane"],activate)
                if name=="live":
                    info["native_vs_oracle"]=[ext.compare(c,u,v) for u,v in
                                              zip(direct,(q,conv,terminal),strict=True)]
                arms[name]=dict(against_native=[s==t for s,t in zip(a["stages"],stages,strict=True)],
                    against_oracle=p.compare_stages(a,direct),terminal=ext.compare(c,y,terminal),
                    hidden_equal=[v==z for v,z in zip(a["hidden"]["steps"],gold["steps"],strict=True)],
                    tapped_equal=a["tapped"]==c.digest(norm))
            comparisons.append(info)
            print("live",panel["seed"],arms["live"],flush=True)
    api.need(path.read_bytes()==seal,"prediction changed")
    attempt.finish(image=p.CHAIN,registry=reg,pipeline=n.PIPE,runtime=RUNTIME,driver=DRIVER,
                   predictions=api.sha(seal),comparisons=comparisons,io=log,model=rig.close_archive())


if __name__=="__main__":
    main(*sys.argv[1:])
