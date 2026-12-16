"""OP166 flat protocol. No label access, scoring or model imports."""
from hashlib import sha256
import struct
import numpy as np

ID="neo-infinity-166-20261215"
N=32
DRAW="23d706a702f9ef8d971d2a605b31caf9bf8f0265cb0a3b1b890ac13e386e8cb2"
PADS="541171b16b6b8182f68e46ab71adb1ac64495a6a0e82f2c2cd8762e5905d5f6e"
ELF="d6a307fc37804c4cc62f1f1f15c9da1a932d8efe576a1124e397f46e6346a8d7"
TAGS=("need","proposal","status","reply")


def check(value,label):
    if not value:
        raise ValueError(label)


def split(raw):
    records=np.frombuffer(raw,"<i4").reshape(N,7456)
    return [(r[:512].reshape(32,16),r[512:640].reshape(8,16),r[640:672],
             r[672:5792].reshape(5,32,32),r[5792:6304].reshape(32,16),
             r[6304:6432].reshape(8,16),r[6432:].reshape(1,32,32)) for r in records]


def address(j):
    norm=np.linalg.norm(j,axis=1,keepdims=True)
    check(np.isfinite(norm).all() and np.all(norm>1.e-7),"address norm")
    return np.rint(j*8192/norm).astype("<i2")


def witness(x):
    v=x.astype("i8")
    check(np.max(abs(v))<=1<<24,"coordinate")
    return (np.sign(v)*((abs(v)+512)//1024)).astype("<i2")


def config(count,fault):
    return struct.pack("<5I",0x3636314e,1,32,count,fault)


def packed(data):
    return data+sha256(data).digest()


def commit(table):
    h=bytes(32)
    for row in table:
        h=sha256(h+sha256(row.tobytes()).digest()).digest()
    return packed(h)+b"".join(packed(row.tobytes()) for row in table)


def pilot():
    # Every accepted prefix has a new row observation. The second edit redirects
    # G. The third edits H. The last two edits test a one-LSB miss then a hit.
    rng=np.random.default_rng(16661)
    keys=address(rng.normal(size=(32,32)))
    k=np.eye(16,dtype="<i4")*(1<<24)
    clean=np.vstack((k,-k))
    x=clean[:8].copy()
    worlds=[]
    for i in range(5):
        images=clean[(np.arange(32)+8)%32].copy()
        if i>=1:
            images[8:16]=clean[16+(np.arange(8)^1)]
        if i>=2:
            images[16:24]=clean[24+(np.arange(8)^1)]
        if i>=3:
            images[0,0]=1
        worlds.append(np.column_stack([images,np.tile(np.arange(16),(32,1))]))
    def forward(z):
        dist=((z[:,None].astype("i8")-clean)**2).sum(2)
        return keys[dist.argmin(1)]
    return 3,keys,clean,x,np.array(worlds,dtype="<i4"),forward


def dialog(send,get,before,pin,pad,owner,jobs,fault):
    check(get(65)==b"R"+pin+before,"boot")
    send(pad)
    check(get(33)==b"D"+owner,"incoming owner")
    records=[]
    taps=[]
    for mode,keys,images,first,tables,forward in jobs:
        tx=sha256()
        rx=sha256()
        def push(blob):
            tx.update(blob)
            send(blob)
        def read(n):
            b=get(n)
            rx.update(b)
            return b
        check(keys.shape==(32,32) and keys.dtype=="<i2" and images.shape==(32,16)
              and first.shape==(8,16) and first.dtype=="<i4" and tables.dtype=="<i4" and
              tables.shape==(5 if mode>=2 else 1,32,32),"lease")
        push(packed(struct.pack("<I",mode))+packed(keys.tobytes())+packed(witness(images).tobytes()))
        live=[]
        for table in tables:
            push(commit(table))
            if fault==1:
                break
            digest=read(33)
            check(digest[:1]==b"H" and digest[1:]!=owner,"live")
            live.append(digest[1:].hex())
            x=first
            push(packed(x.tobytes()))
            for step in range(3):
                request=read(2)
                check(request[:1]==b"Q","query")
                mask=(request[1] & (1<<np.arange(8)))!=0
                q=np.zeros((8,32),"<i2")
                if mask.any():
                    q[mask]=forward(x[mask])
                    push(b"".join(packed(r.tobytes()) for r in q[mask]))
                if fault==3:
                    break
                ans=read(521)
                check(ans[:1]==b"Y","answer")
                status=np.frombuffer(ans[1:9],"u1")
                x=np.frombuffer(ans[9:],"<i4").reshape(8,16)
                check((status<=5).all() and not x[status!=0].any(),"refusal leaked")
                taps.append((request[1],q,status,x))
                if fault==2:
                    break
            if fault:
                break
        check(read(33)==b"Z"+owner,"inner return")
        records.append(dict(mode=mode,tx=tx.hexdigest(),rx=rx.hexdigest(),states=live))
    check(get(1)==b"F","outer return")
    send(pad)
    return records,taps


def columns(rows):
    return {tag:np.stack(z) for tag,z in zip(TAGS,zip(*rows,strict=True),strict=True)}
