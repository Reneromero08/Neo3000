"""V16 CatCAS harness. The transport and the model run in separate processes."""
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
from types import SimpleNamespace
import numpy as np

OLD="ab7f3ab62450d963c91df96d223365b9f3d82d6890dc46bbe71035427a8236b7"
WIRE="be6f90b1cb70bd66511d285a45d26663e3fbea18065eec4c09f6029e7bc59bfb"


def setup():
    path=Path("bin")/("g-ig-"+OLD[:14])
    if path.is_symlink() or sha256(path.read_bytes()).hexdigest()!=OLD:
        raise ValueError("previous module")
    g=SimpleNamespace(**runpy.run_path(str(path)))
    src,w=g.inputs()
    p=src.module("nwire",WIRE)
    c=src.module("motioncap",src.CAP)
    env=c.boot()
    api,rig,driver,a,tr,t,e,d=env
    def save(tag,**bank):
        buf=io.BytesIO()
        np.savez_compressed(buf,**bank)
        raw=buf.getvalue()
        f=Path("relay")/(p.ID+"-"+tag+".npz")
        rig.svc["durable_write"](f,raw)
        c.need(api.sha(f.read_bytes())==api.sha(raw),"wire archive")
        return api.sha(raw)
    def receipt(role,h):
        r=json.loads(t.read(e,Path("relay")/(p.ID+"-"+role+".json"),h))
        c.need(r["id"]==p.ID+"-"+role,"role")
        return r
    def load(tag,h):
        return t.arrays(e,p.ID+"-"+tag,h)
    return g,src,w,p,c,env,save,receipt,load


def check_guest(g,p,api,rig):
    old=g.attach(api,rig)
    previous=rig.call(42,b"",17,42)[0]
    rig.guest=str(api.pin("g-nguest",p.ELF))
    listing=rig.call(42,b"",17,42)[0]
    extra=dict(op=165,name="NEO_CHAIN",lo=0,hi=2047,sc=2048,br=0,bw=0,cp=0,
               receipt_op=165,payload_sha256=True,full_tape=True)
    api.need(listing["modules"]==previous["modules"]+[extra] and listing["n_registered_modules"]==62,"registry")
    body,_=g.chain()
    trace=rig.call(60,body,164,60)[0]
    api.need(trace==old[-1]["chain"],"compatibility")
    return old+[dict(image=p.ELF,registry=api.sha(api.encode(listing["modules"])),chain=trace)]


def launch(api,rig,p,w,seed,pad,count,jobs,fault=0):
    rig.room()
    cfg=p.config(count,fault)
    packet=rig.runner["frame"](165,cfg,sha256(cfg).digest(),seed)
    pin=sha256(packet).digest()
    target=Path("runs")/("n165-"+pin.hex()+".holo")
    api.need(not target.is_symlink(),"symlink")
    if not target.exists():
        rig.svc["durable_write"](target,packet)
    api.need(target.read_bytes()==packet,"initrd")
    vm=rig.vm
    qdir=vm["QDIR"]
    command=[str(vm["QEMU"]),"-L",str(qdir),"-machine","pc,accel=tcg",
             "-m","128M","-smp","1","-no-user-config","-nodefaults",
             "-display","none","-nic","none","-monitor","none",
             "-serial","stdio","-no-reboot","-device","isa-debug-exit,iobase=0xf4,iosize=0x04",
             "-kernel",rig.guest,"-initrd",str(target)]
    api.need(os.getpriority(os.PRIO_PROCESS,0)>=10 and rig.guest==str(api.pin("g-nguest",p.ELF)),"execution")
    environ=dict(os.environ,LD_LIBRARY_PATH=str(qdir.resolve()))
    initial=w.seed_bytes(seed)
    before=sha256(initial).digest()
    owner=sha256(w.marked(initial,pad)).digest()
    api.need(before.hex()==rig.session.w.marked(seed) and before!=owner,"origin")
    rig.boots+=1
    with vm["process"](command,env=environ) as proc:
        logs=p.dialog(lambda b:vm["send"](proc,b),lambda i:vm["read"](proc,i),
                      before,pin,pad,owner,jobs,fault)
        tail,_=proc.communicate(timeout=20)
        msg,=rig.runner["decoded"](subprocess.CompletedProcess(command,proc.returncode,tail))
    api.need(len(logs)==count and msg["opcode"]==165 and msg["initrd_sha256"]==pin.hex()
             and msg["error"]==[0,11,2][fault] and msg["tape_restored_exact"] is True
             and msg["sha_tape_before"]==msg["sha_tape_after"]==before.hex()
             and msg["loans"]==(0 if fault else count),"guest")
    rig.room()
    return dict(seed=seed,owner=owner.hex(),history=logs,receipt=msg)


def main(role,controller):
    g,src,w,p,c,env,save,receipt,load=setup()
    api,rig,driver,a,tr,t,e,d=env
    c.need(role=="commission" and api.pin("g-nremote",controller).resolve()==Path(__file__).resolve(),"entry")
    blocked=["models",a.MASK[0],"relay/neo-guarded-j-20261215-parameters.npz"]
    a.masked(blocked)
    linked=check_guest(g,p,api,rig)
    k,v,q=p.pilot()
    events=[]
    att=api.Attempt(rig,p.ID+"-"+role,controller)
    for fault in range(3):
        values=[]
        def step(i,result):
            if i:
                values.append(result)
            if i<3:
                return q[i]
        ev=launch(api,rig,p,w,17,sha256(bytes([fault])).digest()*256,1,[(k,v,step)],fault)
        events.append(ev)
        print("test",fault,ev["receipt"]["error"],len(values),flush=True)
        if not fault:
            sample=np.stack(values)
    att.finish(events=events,masked=blocked,attached=linked,wirecode=WIRE,pilot=save("pilot",y=sample))


if __name__=="__main__":
    main(*sys.argv[1:])
