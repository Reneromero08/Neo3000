"""Replay with a plain 32-row dictionary. Never invokes a model or guest."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import challenge as challenge
import port as p
from port import check
import oracle as old


def digest(x):
    return sha256(x).digest()


def block(x):
    return x+digest(x)


def q14(x):
    # Ties away from zero, evaluated as exact dyadic fractions.
    v=x.astype(float)/1024
    return np.copysign(np.floor(abs(v)+.5),v).astype("<i2")


def key(x):
    return np.rint(x*8192/np.sqrt((x*x).sum(1))[:,None]).astype("<i2")


def logical(v):
    h=bytes(32)
    for r in v:
        h=digest(h+digest(r.tobytes()))
    return h


def independent(k):
    rows={}
    for v in k:
        n=sum((int(x)&3)<<(2*i) for i,x in enumerate(v))
        while n:
            pivot=n.bit_length()
            if pivot not in rows:
                rows[pivot]=n
                break
            n^=rows[pivot]
    check(len(rows)==32,"binary rank")


class Trace:
    """Consume continuous model inputs in execution order, without a target table."""
    def __init__(self,trace):
        self.x=trace["x"][trace["back"]]
        self.j=trace["j"][trace["back"]]
        self.n=0

    def project(self,x):
        start=self.n
        self.n+=len(x)
        check(self.n<=len(self.x) and np.array_equal(x,self.x[start:self.n]),"Qwen input handoff")
        return self.j[start:self.n]

    def address(self,x):
        return key(self.project(x))


def boot(event,pad,seed,count,fault,jobs,exe):
    cfg=struct.pack("<5I",0x3636314e,1,32,count,fault)
    pin=digest(struct.pack("<8s4I32sII",b"HOLO140",1,166,0,20,digest(cfg),seed,0)+cfg)
    raw=old.w.seed_bytes(seed)
    occupied=old.w.marked(raw,pad)
    owner=digest(occupied)
    before=digest(raw)
    inp=bytearray(raw+cfg+pin+pad)
    out=bytearray(b"R"+pin+before+b"D"+owner)
    view=[]
    logs=[]
    for mode,k,clean,cues,tables,propose in jobs:
        tx=bytearray()
        rx=bytearray()
        witness=q14(clean)
        independent(k)
        tx+=block(struct.pack("<I",mode))+block(k.tobytes())+block(witness.tobytes())
        cache={}
        commits=[]
        for table in tables:
            tx+=block(logical(table))
            for record in table:
                tx+=block(record.tobytes())
            if fault==1:
                break
            mark=old.live(occupied,k,table)
            commits.append(mark.hex())
            rx+=b"H"+mark
            tx+=block(cues.tobytes())
            x=cues
            awake=np.ones(8,dtype=bool)
            transforms=np.tile(np.arange(16),(8,1))
            for step in range(3):
                fresh=np.array([awake[i] and (not mode%2 or (step,i) not in cache or
                       not np.array_equal(cache[step,i][0],x[i])) for i in range(8)])
                mask=sum(1<<int(i) for i in np.flatnonzero(fresh))
                rx+=bytes([ord("Q"),mask])
                proposed=np.zeros((8,32),"<i2")
                if mask:
                    proposed[fresh]=propose(x[fresh])
                    for row in proposed[fresh]:
                        tx+=block(row.tobytes())
                if fault==3:
                    break
                status=np.full(8,5,dtype="u1")
                reply=np.zeros((8,16),"<i4")
                choice=np.full(8,-1,"i2")
                for i in np.flatnonzero(awake):
                    loc=(step,i)
                    if fresh[i]:
                        distances=((k.astype("i8")-proposed[i])**2).sum(1)
                        slot=int(distances.argmin())
                        cache.pop(loc,None)
                    else:
                        slot=cache[loc][1]
                    choice[i]=slot
                    diff=witness.astype("i8")-q14(x[i])
                    close=np.flatnonzero(np.einsum("ij,ij->i",diff,diff)<=2739025)
                    code=1 if not len(close) else 2 if len(close)>1 else 3 if slot!=close[0] else 0
                    status[i]=code
                    if code:
                        awake[i]=False
                        cache.pop(loc,None)
                        continue
                    if mode%2:
                        cache[loc]=(x[i].copy(),slot)
                    record=table[slot]
                    transforms[i]=transforms[i,record[16:]]
                    reply[i]=record[transforms[i]] if step==2 else record[:16]
                rx+=b"Y"+status.tobytes()+reply.tobytes()
                view.append((mask,proposed,status,reply,choice))
                x=reply
                if fault==2:
                    break
            if fault:
                break
        rx+=b"Z"+owner
        logs.append(dict(mode=mode,states=commits,tx=sha256(tx).hexdigest(),rx=sha256(rx).hexdigest()))
        inp+=tx
        out+=rx
    inp+=pad
    out+=b"F"
    msg=dict(opcode=166,initrd_sha256=pin.hex(),error=[0,11,2,8][fault],tape_restored_exact=True,
             loans=0 if fault else count,sha_tape_before=before.hex(),sha_tape_after=before.hex())
    expected=dict(seed=seed,owner=owner.hex(),history=logs,receipt=msg)
    check(expected==event and len(logs)==count,"full serial record, physical or owner hash")
    if exe:
        proc=subprocess.run([exe],input=inp,timeout=30,capture_output=True)
        check(proc.returncode==(3 if fault else 0) and not proc.stderr,str(proc.stderr[:200]))
        check(proc.stdout.startswith(out+b"QEMU_JSON_BEGIN\n"),"sanitized host wire")
        check(json.loads(proc.stdout[len(out):].splitlines()[1])==msg,"host receipt")
    return view,(len(inp)-len(raw)-len(cfg)-32-2*len(pad),len(out)-99)


def compare(bank,taps):
    result={}
    for key,z in zip((*p.TAGS,"choice"),zip(*taps,strict=True),strict=True):
        result[key]=np.stack(z)
        if key!="choice":
            check(np.array_equal(result[key],bank[key]),key+" rows")
    return result


def pilot(rec,pub,exe):
    check(len(rec["events"])==4,"faults")
    for i,event in enumerate(rec["events"]):
        view,_=boot(event,digest(bytes([i]))*256,17,1,i,[p.pilot()],exe)
        if i==0:
            check(compare(pub,view)["need"].tolist()==[255,255,255,0,0,255,0,0,0,0,1,0,0,0,0],"invalidation")


def replay(data,rec,banks,pads,exe=None):
    rows=p.split(data)
    pilot(rec["commission"],banks["public"],exe)
    trace=Trace(banks["trace"])
    events=rec["chain"]["events"]
    check(len(events)==16,"batches")
    results=[]
    endpoints=[]
    traffic=[]
    for batch,event in enumerate(events):
        def jobs():
            for n in [batch*2,batch*2+1]:
                clean,x,change,v,stress,cues,probes=rows[n]
                keys=trace.address(clean)
                for mode in (2+n%2,3-n%2):
                    yield mode,keys,clean,x,v,trace.address
                yield 0,keys[change],clean[change],x,v[0,change][None],trace.address
                yield 1,trace.address(stress),stress,cues,probes,trace.address
        taps,cost=boot(event,pads[8192*batch:8192*(batch+1)],16601+batch,8,0,jobs(),exe)
        check(len(taps)==72,"batch")
        results.extend(taps)
        traffic.append(cost)
        for _,_,status,x,_ in taps[2::3]:
            y=np.zeros((8,32),float)
            ok=status==0
            if ok.any():
                y[ok]=trace.project(x[ok])
            endpoints.append(y)
    check(trace.n==len(trace.x) and np.array_equal(np.stack(endpoints),banks["taps"]["terminal"]),"final handoff")
    result=compare(banks["taps"],results)
    return result,[int(x) for x in np.sum(traffic,axis=0)]


if __name__=="__main__":
    rec=json.loads(challenge.file("commission.json").read_bytes())
    with np.load(challenge.file("public.npz"),allow_pickle=False) as bank:
        pilot(rec,bank,sys.argv[1] if len(sys.argv)>1 else None)
    print("4 public OP166 guest records and all request masks verified")
