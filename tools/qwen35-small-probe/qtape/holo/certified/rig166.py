"""Isolated OP166 CatCAS transport. Use the same pinned CPU tools and firmware."""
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

BASE="ab7f3ab62450d963c91df96d223365b9f3d82d6890dc46bbe71035427a8236b7"
PRE="c3463b60437fd072494534ee45629dd31771e4702cf37ca282607fbf05a8236f"
WIRE="91e296a0583c4c0c54478d0bde9754950b07b90fd888e6faf7918f9151eade1a"


def context():
    f=Path("bin")/("g-ig-"+BASE[:14])
    if f.is_symlink() or sha256(f.read_bytes()).hexdigest()!=BASE:
        raise ValueError("predecessor")
    g=SimpleNamespace(**runpy.run_path(str(f)))
    src,w=g.inputs()
    p=src.module("certport",WIRE)
    c=src.module("motioncap",src.CAP)
    api,rig,driver,a,tr,t,e,d=c.boot()
    def save(tag,**columns):
        buf=io.BytesIO()
        np.savez_compressed(buf,**columns)
        raw=buf.getvalue()
        path=Path("relay")/(p.ID+"-"+tag+".npz")
        rig.svc["durable_write"](path,raw)
        p.check(api.sha(path.read_bytes())==api.sha(raw),"archive")
        return api.sha(raw)
    def load(role,h):
        r=json.loads(t.read(e,Path("relay")/(p.ID+"-"+role+".json"),h))
        p.check(r["id"]==p.ID+"-"+role,"role")
        return r
    def arrays(tag,h):
        return t.arrays(e,p.ID+"-"+tag,h)
    return SimpleNamespace(**locals())


def attach(s):
    rig,api=s.rig,s.api
    links=s.g.attach(api,rig)
    modules=rig.call(42,b"",17,42)[0]["modules"]
    body,_=s.g.chain()
    for op,name,nick,digest in [(165,"NEO_CHAIN","nguest",PRE),(166,"NEO_CERT","certelf",s.p.ELF)]:
        rig.guest=str(api.pin("g-"+nick,digest))
        modules.append(dict(op=op,name=name,lo=0,hi=2047,sc=2048,br=0,bw=0,cp=0,
                            receipt_op=op,payload_sha256=True,full_tape=True))
        listing=rig.call(42,b"",17,42)[0]
        trace=rig.call(60,body,164,60)[0]
        api.need(listing["modules"]==modules and listing["n_registered_modules"]==len(modules)
                 and trace==links[0]["chain"],"V16 compatibility")
        links.append(dict(image=digest,registry=api.sha(api.encode(modules)),chain=trace))
    return links


def launch(s,seed,pad,count,jobs,fault=0):
    rig,api,p=s.rig,s.api,s.p
    rig.room()
    body=p.config(count,fault)
    packet=rig.runner["frame"](166,body,sha256(body).digest(),seed)
    pin=sha256(packet).digest()
    path=Path("runs")/("n166-"+pin.hex()+".holo")
    p.check(not path.is_symlink(),"symlink")
    if not path.exists():
        rig.svc["durable_write"](path,packet)
    p.check(path.read_bytes()==packet and rig.guest==str(api.pin("g-certelf",p.ELF)),"packet")
    vm=rig.vm
    qdir=vm["QDIR"]
    env=dict(os.environ,LD_LIBRARY_PATH=str(qdir.resolve()))
    args=[str(vm["QEMU"]),"-L",str(qdir),"-machine","pc,accel=tcg",
          "-m","128M","-smp","1","-no-user-config","-nodefaults","-display","none",
          "-nic","none","-monitor","none","-serial","stdio","-no-reboot","-device",
          "isa-debug-exit,iobase=0xf4,iosize=0x04","-kernel",rig.guest,"-initrd",str(path)]
    raw=s.w.seed_bytes(seed)
    before=sha256(raw).digest()
    owner=sha256(s.w.marked(raw,pad)).digest()
    p.check(before.hex()==rig.session.w.marked(seed) and before!=owner and
            os.getpriority(os.PRIO_PROCESS,0)>=10,"origin or priority")
    rig.boots+=1
    with vm["process"](args,env=env) as proc:
        records,taps=p.dialog(lambda b:vm["send"](proc,b),lambda n:vm["read"](proc,n),
                              before,pin,pad,owner,jobs,fault)
        tail,_=proc.communicate(timeout=20)
        msg,=rig.runner["decoded"](subprocess.CompletedProcess(args,proc.returncode,tail))
    p.check(msg==dict(opcode=166,initrd_sha256=pin.hex(),error=[0,11,2,8][fault],
                      sha_tape_before=before.hex(),sha_tape_after=before.hex(),
                      tape_restored_exact=True,loans=0 if fault else count)
            and len(records)==count,"completion")
    rig.room()
    return dict(seed=seed,owner=owner.hex(),history=records,receipt=msg),taps


def commission(role,controller):
    s=context()
    p=s.p
    p.check(role=="pilot" and s.api.pin("g-certrig",controller).resolve()==Path(__file__).resolve(),"entry")
    deny=["models",s.a.MASK[0],"relay/neo-guarded-j-20261215-parameters.npz"]
    s.a.masked(deny)
    links=attach(s)
    att=s.api.Attempt(s.rig,p.ID+"-commission",controller)
    events=[]
    for i in range(4):
        record,taps=launch(s,17,sha256(bytes([i])).digest()*256,1,[p.pilot()],i)
        p.check(len(taps)==[15,0,1,0][i],"pilot length")
        if not i:
            packet=p.columns(taps)
            p.check(packet["need"].reshape(5,3).tolist()==[[255]*3,[0,0,255],[0]*3,[0,1,0],[0]*3]
                    and not packet["status"].any(),str(packet["need"].tolist())+" cache or status")
        events.append(record)
        print("pilot",i,record["receipt"]["error"],flush=True)
    att.finish(events=events,masked=deny,attached=links,wirecode=WIRE,public=s.save("public",**packet))


if __name__=="__main__":
    commission(*sys.argv[1:])
