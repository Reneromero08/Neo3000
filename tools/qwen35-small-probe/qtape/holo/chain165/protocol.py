"""OP165 transport and Q24 camera ports. This code has no access to the scoring key."""
from hashlib import sha256
import struct
import numpy as np

ID="neo-infinity-165-20261215"
N=32
DRAW="9d13a843fc922faceb36a662fd07e1ee16d55a77b0ae17d6f9d35412e4ee2f99"
PADS="b274125776d073c60f92678c92b82a39dcb74e635c5d81c54eb890e8f066b68c"
ELF="c3463b60437fd072494534ee45629dd31771e4702cf37ca282607fbf05a8236f"
SKETCH=np.random.default_rng(165032).choice(np.array([-1,1],dtype="i1"),(1024,32))


def check(ok,why):
    if not ok:
        raise ValueError(why)


def split(data):
    rows=np.frombuffer(data,"<i4").reshape(N,672+6*1024)
    return [(r[:512].reshape(32,16),r[512:640].reshape(8,16),r[640:672],
             r[672:].reshape(6,32,32)) for r in rows]


def packed(b):
    return b+sha256(b).digest()


def expected(rows):
    h=bytes(32)
    for r in rows:
        h=sha256(h+sha256(r.tobytes()).digest()).digest()
    return h


def address(z):
    check(np.isfinite(z).all() and (np.linalg.norm(z,axis=1)>1.e-7).all(),"finite address")
    return np.rint(z*8192/np.linalg.norm(z,axis=1,keepdims=True)).astype("<i2")


def start(k,v):
    check(k.shape==(32,32) and v.shape==(32,32) and k.dtype=="<i2" and v.dtype=="<i4","representation")
    return packed(k.tobytes())+packed(expected(v))+b"".join(packed(row.tobytes()) for row in v)


def ask(q):
    check(q.shape==(8,32) and q.dtype=="<i2","query")
    return b"".join(packed(x.tobytes()) for x in q)


def config(count,fault):
    return struct.pack("<5I",0x3536314e,1,32,count,fault)


def pilot():
    rng=np.random.default_rng(165)
    k=address(rng.normal(size=(32,32)))
    v=np.column_stack([rng.integers(-100000,100000,(32,16)),[rng.permutation(16) for i in range(32)]])
    return k,v.astype("<i4"),k[:24].reshape(3,8,32)


def dialog(send,get,initial,pin,mask,owner,jobs,fault):
    check(get(65)==b"R"+pin+initial,"handshake")
    send(mask)
    check(get(33)==b"D"+owner,"loan")
    logs=[]
    for keys,rows,step in jobs:
        inc=sha256()
        out=sha256()
        def push(b):
            inc.update(b)
            send(b)
        def read(n):
            blob=get(n)
            out.update(blob)
            return blob
        push(start(keys,rows))
        h=None
        if fault!=1:
            commit=read(33)
            check(commit[0:1]==b"H" and commit[1:]!=owner,"commit")
            h=commit[1:].hex()
            result=None
            for i in range(1 if fault==2 else 3):
                push(ask(step(i,result)))
                y=read(513)
                check(y[:1]==b"Y","read")
                result=np.frombuffer(y[1:],"<i4").reshape(8,16)
            if not fault:
                step(3,result)
        check(read(33)==b"Z"+owner,"inner return")
        logs.append(dict(state=h,tx=inc.hexdigest(),rx=out.hexdigest()))
    check(get(1)==b"F","return")
    send(mask)
    return logs
