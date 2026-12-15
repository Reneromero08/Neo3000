"""NE15 integer wire, expected after-images and exact checking of every returned word."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

ELF = "1f24ab6ffe26352cc0502ae14eafbee388ebfb0376c08cdb30c438ae626082a4"
BOUND = 1<<26
MAGIC = 0x3531454e
F = "<f4"
U = "<u4"
I = "<i4"


def need(ok,msg):
    if not ok:
        raise ValueError(msg)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def digest(x):
    return sha(np.ascontiguousarray(x).tobytes())


@lru_cache(maxsize=8)
def tape(seed):
    vals = []
    for _ in range(4096):
        seed = (1664525*seed+1013904223)&0xffffffff
        vals.append(seed)
    return np.array(vals,U)


def marked(seed,*parts):
    orig = tape(seed).copy()
    i = 0
    for a in parts:
        z = np.asarray(a).astype(U).ravel()
        orig[i:i+len(z)] += z
        i += len(z)
    return digest(orig)


def fixed(x):
    x = np.asarray(x,float)
    need(np.isfinite(x).all() and x.size>0,"input")
    e = int(np.frexp(np.max(np.abs(x)))[1])-26
    z = np.rint(np.ldexp(x,-e))
    need(abs(z).max()<=BOUND,"Q26 bound")
    return z.astype(I),e


def collapse(x,w):
    # Row vector * column-bank transposed. 1024 terms of at most 2^52.
    need(x.nbytes//4<=1024 and max(abs(x.astype('int64')).max(),
         abs(w.astype('int64')).max())<=BOUND,"unsafe dot")
    raw = w.astype("int64") @ x.astype("int64")
    peak = int(abs(raw).max())
    shift = max(0,(peak-1).bit_length()-26)
    rounded = ((abs(raw)+((1<<shift)//2))>>shift)*np.sign(raw)
    need(abs(rounded).max()<=BOUND,"shift")
    return rounded.astype(I),shift


def header(b,n,r=0,m=0,mode=0,epoch=0):
    return struct.pack("<8I",MAGIC,1,b,n,r,m,mode,epoch)


class Link:
    def __init__(self,c,rig):
        self.rig = rig
        rig.guest = str(c.pin("v15-guest",ELF))
        self.history = []
        (reg,),self.registry = rig.boot(42,b"",17)
        need(reg["n_registered_modules"]==56 and {55,57,58}<=
             {m["op"] for m in reg["modules"]},"registry")

    def run(self,op,data,seed,rows):
        (msg,),h = self.rig.boot(op,data,seed)
        initial = marked(seed)
        need(msg["opcode"]==op and msg["initrd_sha256"]==h and
             msg["sha_tape_before"]==msg["sha_tape_after"]==initial,"binding")
        need(msg["accepted"]==(rows>0) and len(msg["rows"])==rows,"admission")
        for i,row in enumerate(msg["rows"]):
            need(row["index"]==i and row["closed"]==initial,"row restoration")
        self.history.append(dict(seed=seed,packet=h,receipt=msg))
        return msg["rows"]

    def multiply(self,x,first,second,seed=17,off=False):
        b,n=x.shape
        r,m=second.shape
        need(first.shape==(n,r) and 1<=b<=16 and 1<=r<=64 and
             n<=1024 and m<=1024,"dimensions")
        a,ea=fixed(first.T)
        w,ew=fixed(second.T)
        v,ev=fixed(x)
        data = header(b,n,r,m,int(off))+a.tobytes()+w.tobytes()+v.tobytes()
        outputs = []
        for row,u in zip(self.run(57,data,seed,b),v,strict=True):
            if off:
                u=np.zeros_like(u)
            z,sa = collapse(u,a)
            y,sb = collapse(z,w)
            need((sa,sb)==(row["a"],row["b"]) and marked(seed,u)==row["input"]
                 and marked(seed,u,z)==row["latent"] and marked(seed,u,z,y)==row["output"],
                 "OP57 snapshots")
            emitted = np.frombuffer(bytes.fromhex(row["vector"]),I)
            need(np.array_equal(y,emitted),"OP57 integer oracle")
            outputs.append(np.ldexp(emitted.astype(float),ev+ea+ew+sa+sb))
        return np.stack(outputs)

    def guard(self,base,draft,tol=0,seed=19):
        b,n=base.shape
        need(draft.shape==base.shape and 1<=b<=16 and 0<=tol<=4096,"guard shape")
        both=np.stack((base,draft),axis=1).astype(F)
        need(np.isfinite(both).all(),"nonfinite state")
        rows=self.run(55,header(b,n,epoch=tol)+both.tobytes(),seed,b)
        outputs,events=[],[]
        for row,(before,after) in zip(rows,both.view(U),strict=True):
            def order(x):
                return np.where(x>>31,~x,x^0x80000000).astype("int64")
            dist=int(abs(order(before)-order(after)).max())
            rolled=dist>tol
            target=before if rolled else after
            need(row["prefix"]==row["recovered"]==marked(seed,before)
                 and row["draft"]==marked(seed,after) and row["selected"]==marked(seed,target)
                 and row["ulp"]==dist and row["flinch"]==int(rolled),"OP55 checkout")
            data=bytes.fromhex(row["vector"])
            need(data==target.tobytes(),"OP55 output")
            outputs.append(np.frombuffer(data,F))
            events.append(rolled)
        return np.stack(outputs),np.array(events)

    def vote(self,claims,control="live",epoch=15,seed=23):
        lanes=np.asarray(claims,F).reshape(-1,3)
        b=len(lanes)
        need(1<=b<=256 and np.isfinite(lanes).all(),"margins")
        v=np.ones((b,3,4),U)
        v[:,:,0]=[1,2,3]
        v[:,:,1]=epoch
        v[:,:,2]=lanes.view(U)
        if control=="stale":
            v[:,1,1]-=1
        elif control=="dup":
            v[:,1,0]=1
        elif control=="invalid":
            v[:,2,3]=0
        else:
            need(control=="live","variant")
        rows=self.run(58,header(b,3,epoch=epoch)+v.tobytes(),seed,b)
        out=[]
        for row,k,x in zip(rows,v,lanes,strict=True):
            expected = int(np.sign(x[0])) if control=="live" and np.all(np.sign(x)==np.sign(x[0])) else 0
            val,=struct.unpack("<i",bytes.fromhex(row["vector"]))
            need(row["claims"]==marked(seed,k) and val==expected,"OP58 vote")
            out.append(val)
        return np.array(out).reshape(claims.shape[:-1])

    def seal(self,rig,study,role):
        rows=self.history
        raw=json.dumps(rows,separators=(",",":"),allow_nan=False).encode()
        path=Path("relay")/(study+"-"+role+".trace")
        rig.svc["durable_write"](path,raw)
        need(sha(path.read_bytes())==sha(raw),"trace storage")
        return dict(guest=ELF,registry=self.registry,trace=sha(raw),programs=len(rows),
            rows=sum(len(x["receipt"]["rows"]) for x in rows),
            opcounts={str(k):sum(x["receipt"]["opcode"]==k for x in rows) for k in [55,57,58]},
            packets=[x["packet"] for x in rows])
