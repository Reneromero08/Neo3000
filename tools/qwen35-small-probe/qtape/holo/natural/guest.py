"""OP164 isolated CatCAS client. TCG, private UART and opt-in V16 standard + leaf."""
from hashlib import sha256
import os
from pathlib import Path
import runpy
import struct
import subprocess
import sys
from types import SimpleNamespace
import numpy as np

ENC="2efd5eba84f77886a1f3483cb24c9ccc61e22a438560461249d45aa2fa94edc3"
WIRE="75d8943ba733c0a8d786f27185b7ecd6e8640badcf9a65ae2fa5d8db81e7a4de"
BASE="1a457de58060a2ede72ba190d6a72b4a7459377a198e34ef0df51d8b67b31062"
ELF="5fb23772f14678cef8c974067cfcb5c596a26067fcdec0986128697d7c90971f"


PILOT_CONTROLLER="6bdabfa9d60796e93322611df7e35ec1b285749afa7317d46cb7588e4c47de21"


def inputs():
    path=Path("bin")/("g-ienc-"+ENC[:14])
    if path.is_symlink() or sha256(path.read_bytes()).hexdigest()!=ENC:
        raise ValueError("encoder linkage")
    src=SimpleNamespace(**runpy.run_path(str(path)))
    return src,src.module("iwire",WIRE)


def masks(src,pilot):
    blocked=["models","bin/g-iimage-"+src.X[:14],"relay/neo-janchors-20261215-fit.npz",
             "relay/neo-guarded-j-20261215-parameters.npz","relay/"+src.ID+"-vectors.npz"]
    if pilot:
        blocked+=["bin/g-ilayout-"+src.LAYOUT[:14],"relay/"+src.ID+"-values.npz"]
    return blocked


def chain():
    programs=sha256(b"NEO R601").digest()
    body=struct.pack("<4s5I",b"R601",4096,4,164,3,8)+b"".join(
        sha256(programs+bytes([j])).digest() for j in range(8))
    trace=sha256()
    s,x,y=164,3,8
    for _ in range(4096):
        s=(s^(s<<13))&0xffffffff
        s^=s>>17
        s=(s^(s<<5))&0xffffffff
        for i,k in enumerate(struct.unpack_from("<4I",body,24+16*(s>>28))):
            if i&1:
                y=(y+k*x)&0xffffffff
            else:
                x=(x+k*y)&0xffffffff
        trace.update(struct.pack("<3I",s,x,y))
    return body,dict(x=x,y=y,state=s,steps=4096,trace_sha256=trace.hexdigest(),accepted=True)


def attach(api,rig):
    rig.guest=str(api.pin("g-stock",api.STOCK))
    stock=rig.call(42,b"",17,42)[0]
    wanted=stock["modules"]+[dict(op=j,name=name,lo=0,hi=3999,sc=4000,br=0,bw=0,cp=0)
                             for j,name in [(60,"R601"),(61,"F611_FIXED_MODEL"),(62,"R621")]]
    body,truth=chain()
    receipts=[]
    for nick,h in (("irelease",BASE),("iguest",ELF)):
        rig.guest=str(api.pin("g-"+nick,h))
        listing=rig.call(42,b"",17,42)[0]
        if h==ELF:
            wanted.append(dict(op=164,name="NEO_NATURAL",lo=0,hi=2047,sc=2048,br=0,bw=0,cp=0,
                               receipt_op=164,payload_sha256=True,full_tape=True))
        api.need(listing["n_registered_modules"]==len(wanted) and listing["modules"]==wanted,"V16 registry")
        res=rig.call(60,body,164,60)[0]
        api.need(all(res[k]==v for k,v in truth.items()),"OP60 direct trace")
        receipts.append(dict(image=h,registry=api.sha(api.encode(listing["modules"])),chain=res))
    api.need(receipts[0]["chain"]==receipts[1]["chain"],"cross-image trace")
    return receipts


def launch(api,rig,w,n,frames,seed,mask,fault=0):
    rig.room()
    cfg=w.config(n,len(frames),fault if fault<=2 else 0)
    packet=rig.runner["frame"](164,cfg,sha256(cfg).digest(),seed)
    pin=sha256(packet).digest()
    target=Path("runs")/("n164-"+pin.hex()+".holo")
    api.need(not target.is_symlink(),"symlink")
    if not target.exists():
        rig.svc["durable_write"](target,packet)
    api.need(target.read_bytes()==packet,"private initrd")
    vm=rig.vm
    qdir=vm["QDIR"]
    command=[str(vm["QEMU"]),"-L",str(qdir),"-machine","pc,accel=tcg",
             "-m","128M","-smp","1","-no-user-config","-nodefaults",
             "-display","none","-nic","none","-monitor","none",
             "-serial","stdio","-no-reboot","-device","isa-debug-exit,iobase=0xf4,iosize=0x04",
             "-kernel",rig.guest,"-initrd",str(target)]
    api.need(os.getpriority(os.PRIO_PROCESS,0)>=10 and rig.guest==str(api.pin("g-iguest",ELF)),"execution")
    env=dict(os.environ,LD_LIBRARY_PATH=str(qdir.resolve()))
    initial=w.seed_bytes(seed)
    before=sha256(initial).digest()
    owner=sha256(w.marked(initial,mask)).digest()
    api.need(before.hex()==rig.session.w.marked(seed) and before!=owner,"origin")
    rig.boots+=1
    with vm["process"](command,env=env) as proc:
        history,outputs=w.session(lambda b:vm["send"](proc,b),lambda i:vm["read"](proc,i),
                                  before,pin,mask,n,frames,fault,owner)
        tail,_=proc.communicate(timeout=20)
        msg,=rig.runner["decoded"](subprocess.CompletedProcess(command,proc.returncode,tail))
    api.need(msg["opcode"]==164 and msg["initrd_sha256"]==pin.hex() and msg["error"]==[0,2,8,3,4,5,6][fault]
             and msg["tape_restored_exact"] is True and msg["sha_tape_before"]==msg["sha_tape_after"]==before.hex()
             and msg["loans"]==(0 if fault else len(frames)) and msg["checks"]==(0 if fault else len(frames)*2),
             "guest completion")
    rig.room()
    return dict(seed=seed,width=n,fault=fault,owner=owner.hex(),history=history,receipt=msg),outputs


def main(role,controller,*pins):
    src,w=inputs()
    c,env,save,receipt,bank=src.start()
    api,rig,driver,a,tr,t,e,d=env
    c.need(role in ("commission","tape") and api.pin("g-ig",controller).resolve()==Path(__file__).resolve(),"role")
    pilot=role=="commission"
    blocked=masks(src,pilot)
    a.masked(blocked)
    attached=attach(api,rig)
    print("V16 verified",flush=True)
    events=[]
    data={}
    if pilot:
        scenes=w.pilots()
        att=api.Attempt(rig,src.ID+"-"+role,controller)
        for i,fault in enumerate((0,0,1,2,3,4,5,6)):
            n=32 if i==0 else 4 if i==1 else 8
            mask=sha256(bytes([i])).digest()*256
            frames=list(enumerate(scenes[:1 if fault else 2]))
            ev,rows=launch(api,rig,w,n,frames,17,mask,fault)
            events.append(ev)
            if not fault:
                data[f"r{n}"],data[f"v{n}"]=w.arrays(rows)
            print("test",i,ev["receipt"]["error"],flush=True)
        att.finish(release=BASE,module=ELF,wirecode=WIRE,masked=blocked,attached=attached,
                   events=events,pilot=save("pilot",**data))
        return
    encoded,commissioned,owners=pins
    er=receipt("encode",encoded)
    cr=receipt("commission",commissioned)
    api.need(er["controller"]==ENC and cr["controller"]==PILOT_CONTROLLER and er["source"]==src.X and
             cr["module"]==ELF and cr["attached"]==attached and
             [b["receipt"]["error"] for b in cr["events"]]==[0,0,2,8,3,4,5,6],"study pins")
    layout=np.frombuffer(api.pin("g-ilayout",src.LAYOUT).read_bytes(),"<u4")
    j=t.arrays(e,src.ID+"-values",er["values"])["j"]
    api.need(np.array_equal(np.sort(layout),np.arange(src.N*96)) and c.digest(j)==er["projected"],"layout")
    scenes=j[layout].reshape(src.N,3,32,32)
    pads=api.pin("g-iowners",owners).read_bytes()
    api.need(len(pads)==16384 and pads[:8192]!=pads[8192:],"two upstream owners")
    att=api.Attempt(rig,src.ID+"-"+role,controller)
    for which,seed in enumerate(w.SEEDS):
        for n in w.SIZES:
            rows=[]
            for lo in range(0,src.N,w.BATCH):
                frames=list(enumerate(scenes[lo:lo+w.BATCH],lo))
                event,out=launch(api,rig,w,n,frames,seed,pads[8192*which:8192*(which+1)])
                rows.extend(out)
                events.append(event)
                print("loans",which,n,len(rows),flush=True)
            data[f"r{which}_{n}"],data[f"v{which}_{n}"]=w.arrays(rows)
    att.finish(encode=encoded,commission=commissioned,owners=owners,layout=src.LAYOUT,
               release=BASE,module=ELF,wirecode=WIRE,masked=blocked,attached=attached,
               events=events,taps=save("taps",**data))


if __name__=="__main__":
    main(*sys.argv[1:])
