"""Read-only replay. Python integer arithmetic independent of the sending adapter."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import struct

import numpy as np


def check(cond,msg):
    if not cond:
        raise ValueError(msg)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read(file,h):
    check(not file.is_symlink(),"link")
    data=file.read_bytes()
    check(sha(data)==h,"artifact")
    return data


@lru_cache(maxsize=8)
def initial(seed):
    v=[]
    for _ in range(4096):
        seed=(1664525*seed+1013904223)%2**32
        v.append(seed)
    return tuple(v)


def mark(seed,words=()):
    t=list(initial(seed))
    for i,value in enumerate(words):
        t[i]=(t[i]+value)%2**32
    return sha(struct.pack("<4096I",*t))


def dot(x,flat):
    n=len(x)
    nums=[sum(a*b for a,b in zip(x,flat[i:i+n],strict=True)) for i in range(0,len(flat),n)]
    shift=0
    while any(abs(k)>(2**26<<shift) for k in nums):
        shift+=1
    def rounded(v):
        magnitude,rem=divmod(abs(v),2**shift)
        return (-1 if v<0 else 1)*(magnitude+int(rem*2>=2**shift))
    return tuple(map(rounded,nums)),shift


def order(v):
    return 0xffffffff-v if v>=2**31 else v+2**31


def inspect(raw,trace):
    msg=trace["receipt"]
    key=trace["packet"]
    check(key==sha(raw)==msg["initrd_sha256"],"packet digest")
    magic,ver,op,flags,size,tag,seed,pad=struct.unpack_from("<8s4I32s2I",raw)
    check((magic,ver,op,flags,size,tag.hex(),seed,pad)==
          (b"HOLO140\0",1,msg["opcode"],0,len(raw)-64,sha(raw[64:]),trace["seed"],0),"envelope")
    base=mark(seed)
    check(msg["tape_restored_exact"] and base==msg["sha_tape_before"]==msg["sha_tape_after"],"closure")
    abi,v,b,n,r,m,mode,epoch=struct.unpack_from("<8I",raw,64)
    check((abi,v)==(0x3531454e,1) and 0<b<=256 and 0<n<=1024 and op in (55,57,58),"ABI")
    fmt="i" if op==57 else "I"
    values=struct.unpack("<"+str((len(raw)-96)//4)+fmt,raw[96:])
    if op==57:
        ok=(mode<2 and not epoch and 1<=r<=64 and 1<=m<=1024 and b<=16
            and len(values)==n*r+r*m+n*b and all(abs(z)<=2**26 for z in values))
    elif op==55:
        ok=(r==m==mode==0 and b<=16 and epoch<=4096 and len(values)==2*b*n
            and all(x&0x7f800000!=0x7f800000 for x in values))
    else:
        ok=(r==m==mode==0 and n==3 and epoch>0 and len(values)==12*b
            and all(x<=1 for x in values[3::4]) and all(x&0x7f800000!=0x7f800000 for x in values[2::4]))
    check(msg["accepted"]==ok and len(msg["rows"])==(b if ok else 0),"admission")
    result=dict(op=op,seed=seed,mode=mode,x=[],y=[],other=[],shifts=[],rolls=0)
    for i,row in enumerate(msg["rows"]):
        check(row["index"]==i and row["closed"]==base,"row return")
        out=bytes.fromhex(row["vector"])
        if op==57:
            first,second=values[:n*r],values[n*r:(n+m)*r]
            start=(n+m)*r+i*n
            source=values[start:start+n]
            x=(0,)*n if mode else source
            z,sa=dot(x,first)
            y,sb=dot(z,second)
            check(mark(seed,x)==row["input"] and mark(seed,x+z)==row["latent"]
                  and mark(seed,x+z+y)==row["output"],"midpoint")
            check(out==struct.pack("<%di"%m,*y) and (sa,sb)==(row["a"],row["b"]),"OP57")
            result["x"].append(source)
            result["y"].append(y)
            result["shifts"].append(sa+sb)
        elif op==55:
            j=2*n*i
            x,y=values[j:j+n],values[j+n:j+2*n]
            err=max(abs(order(a)-order(b)) for a,b in zip(x,y))
            take=x if err>epoch else y
            check(mark(seed,x)==row["prefix"]==row["recovered"] and mark(seed,y)==row["draft"]
                  and mark(seed,take)==row["selected"] and row["ulp"]==err
                  and row["flinch"]==int(err>epoch) and out==struct.pack("<%dI"%n,*take),"OP55")
            result["x"].append(x)
            result["other"].append(y)
            result["y"].append(take)
            result["rolls"]+=int(err>epoch)
        else:
            claims=values[12*i:12*i+12]
            ids,epochs,words,valid=[claims[j::4] for j in range(4)]
            signs={(-1 if k>>31 else 1) if k&0x7fffffff else 0 for k in words}
            agree=(sorted(ids)==[1,2,3] and set(epochs)=={epoch} and all(valid) and len(signs)==1)
            chosen=next(iter(signs)) if agree else 0
            check(row["claims"]==mark(seed,claims) and out==struct.pack("<i",chosen),"OP58")
            result["x"].append(words)
            result["y"].append(chosen)
    return result


def replay(path,root,digest):
    d=json.loads(read(path.with_suffix(".json"),digest))
    trace=read(path.with_suffix(".trace"),d["trace"])
    records=json.loads(trace)
    check([x["packet"] for x in records]==d["packets"] and len(records)==d["programs"],"chain")
    replayed=[]
    for entry in records:
        h=entry["packet"]
        check(len(h)==64 and len(bytes.fromhex(h))==32,"hash name")
        replayed.append(inspect(read(root/("v12-"+h+".holo"),h),entry))
    check(sum(len(t["y"]) for t in replayed)==d["rows"],"rows")
    for op,n in d["opcounts"].items():
        check(sum(t["op"]==int(op) for t in replayed)==n,"op count")
    return d,replayed


def real(batch,e):
    return np.ldexp(np.asarray(batch["y"],float),np.asarray(batch["shifts"],int)[:,None]+e)


def decode(packets,digest,duplicate=None):
    vals=np.vstack([real(t,0) for t in packets])
    for e in range(-160,65):
        attempt=np.ldexp(vals,e)
        if sha(attempt.tobytes())==digest:
            if duplicate:
                check(sha(np.repeat(attempt.astype("<f4"),2,0).tobytes())==duplicate,"cast")
            return attempt,e
    raise ValueError("no common scale")


def sender(data,rows):
    live=np.asarray(data["shared"],"<f8")
    check(len(rows)==48,"sender length")
    scales=[]
    for i in range(16):
        group=live[i*8:i*8+8]
        _,e=decode([rows[i]],sha(group.tobytes()))
        scales.append(e)
        other,off=rows[i+16],rows[i+32]
        check([rows[i]["seed"],other["seed"]]==[17,0xDEADBEEF] and off["mode"]==1
              and rows[i]["x"]==other["x"]==off["x"] and not np.any(off["y"])
              and np.array_equal(real(other,e),group),"A duplicate")
    return scales

def receiver(data,rows,a):
    # The affine intercept fixes the input exponent. Recover the exact wire
    # order from unique quantized J rows without opening any question keys.
    shared=np.asarray(a["shared"],"<f8")
    idx={tuple(k):i for i,k in enumerate(np.rint(shared*2**25).astype(int))}
    check(len(idx)==128 and len(rows)==135,"wire keys")
    arriving=np.vstack([row["x"] for row in rows[:16]])
    order=[idx[tuple(x[:-1])] for x in arriving]
    z=shared[order]
    check(sorted(order)==list(range(128)) and sha(np.column_stack((z,z*0+0.)).tobytes())==data["wire"],
          "external order")
    wrong=np.roll(z,-1,axis=0)
    wrong=wrong/np.linalg.norm(wrong,axis=1,keepdims=True)*np.linalg.norm(z,axis=1,keepdims=True)
    out={}
    for j,name in enumerate("BC"):
        block=rows[64*j:64*j+64]
        m=data["details"][name]
        values,e=decode(block[:16],m["emitted"],m["consumed"]["live"])
        check(sha(z.tobytes())==data["common"][name],"common")
        for k,(label,source) in enumerate([("live",z),("shift",wrong),("disabled",np.zeros_like(z)),("live",z)]):
            part=block[16*k:16*k+16]
            check(all(t["seed"]==(0xDEADBEEF if k==3 else 17) for t in part),"seed")
            inp=np.column_stack((source,np.ones(128)))
            check(np.array_equal(np.rint(inp*2**25),np.vstack([t["x"] for t in part])),"reconstruction input")
            y=np.vstack([real(t,e) for t in part])
            if label=="live":
                check(np.array_equal(y,values),"repeat")
            check(sha(np.repeat(y.astype("<f4"),2,0).tobytes())==m["consumed"][label],"neural cast")
        out[name]=e
    def claims(label):
        return np.stack([data["donor"],*[data["arms"][k][label] for k in "BC"]],axis=2).astype("<f4")
    original=claims("live")
    for j,(pkt,tag) in enumerate(zip(rows[128:],["decision","decision",None,None,None,"fault","wrong"],strict=True)):
        expected=claims("shift") if tag=="wrong" else original.copy()
        if tag=="fault":
            expected[:,:,2]*=-1
        check(np.asarray(pkt["x"],"<u4").tobytes()==expected.tobytes(),"margin binding")
        choice=np.asarray(data[tag]).ravel() if tag else np.zeros(256)
        check(np.array_equal(pkt["y"],choice),"published vote")
    return out


def beta(data,rows):
    converted={}
    for i,mark in enumerate(data["scales"]):
        check(mark["index"]==i and rows[i]["op"]==57,"beta schedule")
        x=real(rows[i],mark["scale"])
        check(sha(x.tobytes())==mark["emitted"],"beta emission")
        converted[i]=x
    check(len(converted)==sum(t["op"]==57 for t in rows),"scales")
    labels=data["arms"]
    for tag,index in [("rank16",0),("rank12",6),("rank6",10),("disabled",4)]:
        pair=np.vstack([converted[index],converted[index+1]])
        check(sha(pair.astype("<f4").tobytes())==labels[tag]["gate"]["digest"],"SVD draft")
        if tag!="disabled":
            check(sha(pair.tobytes())==labels[tag]["output"]==labels[tag]["seed_replay"]
                  and np.array_equal(pair,np.vstack([converted[index+2],converted[index+3]])),"SVD repeat")
    meta=labels["radix"]
    b1,b2=meta["limbs"]
    check(len(converted)==14+4*b1*b2,"limbs")
    for seed in (0,1):
        # Independent assembly as Python integers and exact FP32 nearest-neighbor checks.
        acc=np.zeros((32,16),object)
        for a in range(b1):
            for b in range(b2):
                index=14+2*((seed*b1+a)*b2+b)
                part=np.vstack([converted[index],converted[index+1]])
                check(np.array_equal(part,np.rint(part)),"dyadic reconstruction")
                acc+=part.astype(np.int64).astype(object)*128**(a+b)
        encoded=nearest(acc,sum(meta["exponents"]))
        check(sha(encoded.tobytes())==meta["gate"]["digest"]==meta["seed_replay"]==meta["output"],"radix gate")
    checks=list(data["controls"].values())
    for tag,m in labels.items():
        checks.extend([m["guard"],m["hidden_guard"]])
        check(m["guard"]["draft"]==m["gate"]["digest"] and m["guard"]["base"]==data["beta"]
              and m["hidden_guard"]["draft"]==m["hidden"]["digest"]
              and m["guarded"]["digest"]==m["hidden_guard"]["base"]==data["hidden"],"state linkage")
    visited=[]
    for d in checks:
        i=d["index"]
        visited.extend([i,i+1])
        pair=rows[i:i+2]
        for name,key in [("base","x"),("draft","other"),("selected","y")]:
            check(sha(np.vstack([t[key] for t in pair]).astype("<u4").tobytes())==d[name],"state")
        check(d["rolled"]==sum(t["rolls"] for t in pair) and d["accepted"]+d["rolled"]==32,"guard counts")
    check(sorted(visited)==[i for i,k in enumerate(rows) if k["op"]==55],"all guards")
    return dict(guards=len(visited),emissions=len(converted))


def nearest(nums,e):
    from fractions import Fraction
    scale=Fraction(2)**e
    def pick(v):
        exact=int(v)*scale
        mid=np.float32(float(exact))
        candidates=np.array([np.nextafter(mid,np.float32(t)) for t in (-np.inf,np.inf)]+[mid],"<f4")
        def key(z):
            return abs(Fraction(float(z))-exact),int(z.view("<u4"))%2
        return min(candidates,key=key)
    return np.asarray([[pick(v) for v in row] for row in nums],"<f4")
