"""OP163. Same audited CatCAS firmware, QEMU command and noninteractive serial link as V11."""
from hashlib import sha256
import os
from pathlib import Path
import runpy
import struct
import subprocess
import sys
from types import SimpleNamespace

import numpy as np

NATIVE="16251b38968a52a6c5e15dea7a3eab14d8064418d45193360917bd286617b53f"
GUEST="32fba3a3dc73a5394cdc7a959f6c1578d4750d9bf8ae1527b3d4a4486ef8d4ea"
DARK=0xdeadbeef


def native():
    p=Path("bin")/("g-unat-"+NATIVE[:14])
    if p.is_symlink() or sha256(p.read_bytes()).hexdigest()!=NATIVE:
        raise ValueError("runtime")
    return SimpleNamespace(**runpy.run_path(str(p)))


def attach(api,rig):
    rig.register()
    rig.guest=str(api.pin("g-uguest",GUEST))
    index,_=rig.call(42,b"",17,42)
    last=dict(op=163,name="NEO_STREAM",lo=0,hi=1023,sc=1024,br=0,bw=0,cp=0,receipt_op=163,
              payload_sha256=True,full_tape=True)
    api.need(index["modules"]==rig.registry["modules"]+[last] and index["n_registered_modules"]==61,"registry")
    return api.sha(api.encode(index["modules"]))


def levels(limit):
    return [v for v in (8,32,128,512,2048,8192) if v<=limit]


def word(k,v):
    key=np.rint(k*4).astype("i1")
    if not np.array_equal(key/4,k) or k.shape!=(16,) or v.shape!=(32,) or not np.max(abs(v))<2.:
        raise ValueError("write")
    return key.tobytes()+np.rint(v*2**24).astype("<i4").tobytes()


def boot(api,rig,seed,limit,streams,error=0):
    need=api.need
    rig.room()
    count=len(streams)
    need(limit in (8,32,128,512,2048,8192) and 1<=count<=32,"size")
    data=struct.pack("<5I",0x3833554e,1,count,limit,int(error==7))
    packet=rig.runner["frame"](163,data,sha256(data).digest(),seed)
    pin=sha256(packet).digest()
    target=Path("runs")/("u163-"+pin.hex()+".holo")
    need(not target.is_symlink(),"link")
    if not target.exists():
        rig.svc["durable_write"](target,packet)
    need(target.read_bytes()==packet,"config")
    vm=rig.vm
    qdir=vm["QDIR"]
    command=[str(vm["QEMU"]),"-L",str(qdir),"-machine","pc,accel=tcg",
             "-m","128M","-smp","1","-no-user-config","-nodefaults",
             "-display","none","-nic","none","-monitor","none",
             "-serial","stdio","-no-reboot","-device","isa-debug-exit,iobase=0xf4,iosize=0x04",
             "-kernel",rig.guest,"-initrd",str(target)]
    need(os.getpriority(os.PRIO_PROCESS,0)>=10 and rig.guest==str(api.pin("g-uguest",GUEST)),"execution")
    env=dict(os.environ,LD_LIBRARY_PATH=str(qdir.resolve()))
    base=bytes.fromhex(rig.session.w.marked(seed))
    get,send=vm["read"],vm["send"]
    logs=[]
    answers=[]
    rig.boots+=1
    with vm["process"](command,env=env) as proc:
        need(get(proc,65)==b"R"+pin+base,"greeting")
        for stream in streams:
            incoming=sha256()
            outgoing=sha256()
            rows=[]
            log=[]
            last=0
            for end,(ops,q) in zip(levels(limit),stream,strict=True):
                for _ in range(last,end,8):
                    block=b"".join(word(*next(ops)) for j in range(8))
                    if error==2:
                        block=bytes(16)+block[16:]
                    sig=sha256(block).digest() if error!=9 else bytes(32)
                    incoming.update(block+sig)
                    send(proc,block+sig)
                need(next(ops,None) is None,"segment")
                if error in (2,9):
                    break
                pre=get(proc,33)
                need(pre[0:1]==b"H" and pre[1:]!=base,"live")
                outgoing.update(pre)
                ask=np.rint(q*4).astype("i1").tobytes()
                need(len(ask)==32,"question")
                incoming.update(ask)
                send(proc,ask)
                if error==7:
                    break
                response=get(proc,65+1280)
                outgoing.update(response)
                need(response[:1]==b"Y" and response[33:65]==pre[1:],"undo swap")
                y=np.frombuffer(response[65:],"<i4").reshape(5,2,32)
                need(np.array_equal(y[3],y[4,::-1]),"carrier intervention")
                rows.append(y)
                log.append([pre[1:].hex(),response[1:33].hex()])
                last=end
            if error:
                break
            closed=get(proc,289)
            need(closed==b"Z"+base+bytes(256),"clear and restore")
            outgoing.update(closed)
            logs.append(dict(input=incoming.hexdigest(),output=outgoing.hexdigest(),states=log,
                             restored=closed[1:33].hex()))
            answers.append(np.stack(rows))
            rig.room()
        tail,_=proc.communicate(timeout=20)
        msg,=rig.runner["decoded"](subprocess.CompletedProcess(command,proc.returncode,tail))
    need(msg["opcode"]==163 and msg["initrd_sha256"]==pin.hex() and msg["error"]==error and
         msg["tape_restored_exact"] is True and msg["sha_tape_before"]==msg["sha_tape_after"]==base.hex() and
         msg["loans"]==(0 if error else count) and msg["checks"]==(0 if error else len(levels(limit))*count),
         "guest completion")
    return dict(seed=seed,limit=limit,sequences=logs,receipt=msg),np.asarray(answers)


def pilot(role,controller):
    n=native()
    c,env=n.boot()
    api,rig,driver,a,tr,t,e,d=env
    c.need(role=="pilot" and api.pin("g-uio",controller).resolve()==Path(__file__).resolve(),"role")
    a.masked(["models",a.MASK[0],"bin/g-mpnet-"+a.MP[:14]])
    registry=attach(api,rig)
    att=api.Attempt(rig,n.NAME+"-commission",controller)
    k=np.zeros((4,16))
    k[:,:3]=.5
    k[:,3:7]=(1-2*np.eye(4))*.25
    def case(limit):
        rng=np.random.default_rng(295172)
        for i,end in enumerate(levels(limit)):
            def group(length):
                for j in range(length):
                    yield k[j%4],rng.uniform(-.4,.4,32)
            yield group(end-(end//4 if i else 0)),k[:2]
    rec=[]
    for seed in (17,DARK):
        log,v=boot(api,rig,seed,512,[case(512),case(512)])
        c.need(np.array_equal(v[0],v[1]),"reuse")
        rec.append(log)
        if seed==17:
            expected=v
        else:
            c.need(np.array_equal(expected,v),"dirty seed")
        print("seed",seed,flush=True)
    for err in (7,2,9):
        log,_=boot(api,rig,17,8,[case(8)],err)
        rec.append(log)
        print("fault",err,flush=True)
    att.finish(worker=GUEST,registry=registry,events=rec,digest=c.digest(expected))


if __name__=="__main__":
    pilot(*sys.argv[1:])
