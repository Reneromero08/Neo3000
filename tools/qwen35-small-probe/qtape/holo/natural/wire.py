"""Numeric protocol. No model, final labels, fit or answer scoring."""
from hashlib import sha256
import struct
import numpy as np

SIZES=(4,8,16,32)
LEVELS=(512,8192)
SEEDS=(17,0xdeadbeef)
BATCH=12


def check(ok,why):
    if not ok:
        raise ValueError(why)


def config(n,count,fault=0):
    return struct.pack("<5I",0x3436314e,1,n,count,fault)


def packed(blob):
    return blob+sha256(blob).digest()


def perm(n,seed):
    a=list(range(n))
    for i in range(n-1,0,-1):
        seed=(seed*1664525+1013904223)&0xffffffff
        j=(seed>>8)%(i+1)
        a[i],a[j]=a[j],a[i]
    return np.asarray(a)


def inputs(scene,n,frame):
    check(scene.shape==(3,32,32) and np.isfinite(scene).all(),"scene")
    keys=scene[:2,:n]
    norm=np.linalg.norm(keys,axis=2,keepdims=True)
    check(np.min(norm)>1e-6 and np.max(abs(scene[2,:n]))<2,"range")
    keys=np.rint(8192*keys/norm).astype("<i2")
    values=np.rint(scene[2,:n]*2**24).astype("<i4")
    seed=(164016+frame*42737+n*919)&0xffffffff
    return keys,values,seed


def probes(n,seed,i):
    return np.array([perm(n,seed^0x71234567^((i+1)*241297)),
                     perm(n,seed^0xbadbeef^((i+1)*238133))])


def prepare(scene,n,frame,fault=0):
    keys,values,seed=inputs(scene,n,frame)
    if fault==3:
        keys[0,1]=keys[0,0]
    start=packed(struct.pack("<I",seed))+packed(keys[0].tobytes())
    def messages(parity):
        for a in 2*perm(n//2,seed+parity)+parity:
            yield packed(keys[0,a].tobytes()+values[a].tobytes())
    cold=b"".join(messages(0))
    hot=b"".join(messages(1))
    if fault==3:
        return start,[]
    if fault==4:
        return start+cold[:192]+bytes(32),[]
    if fault==5:
        return start+packed(keys[1,0].tobytes()+values[0].tobytes()),[]
    if fault==6:
        return start+packed(keys[0,0].tobytes()+struct.pack("<i",1<<25)+bytes(124)),[]
    if fault==1:
        return start+cold,[]
    asks=[]
    for i in range(1 if fault==2 else 2):
        order=probes(n,seed,i)
        ask=b"".join(packed(keys[j,a].tobytes()) for j in (0,1) for a in order[j])
        asks.append((hot,ask))
    return start+cold,asks


def session(send,get,initial,pin,mask,n,frames,error,owner):
    """A checksum right before sending the first cue is mandatory at each read."""
    check(get(65)==b"R"+pin+initial,"hello")
    send(mask)
    check(get(33)==b"D"+owner,"dirty origin")
    history=[]
    responses=[]
    for frame,scene in frames:
        inc=sha256()
        out=sha256()
        def push(b):
            inc.update(b)
            send(b)
        def read(k):
            b=get(k)
            out.update(b)
            return b
        start,asks=prepare(scene,n,frame,error)
        push(start)
        commits=[]
        answers=[]
        for writes,cues in asks:
            push(writes)
            pre=read(33)
            check(pre[:1]==b"H" and pre[1:]!=owner,"commit before read")
            push(cues)
            if error==2:
                break
            ans=read(1+2*n+384*n+64)
            check(ans[:1]==b"Y" and ans[-32:]==pre[1:] and ans[1+258*n:33+258*n]!=pre[1:],"swap undo")
            routes=np.frombuffer(ans[1:1+2*n],"u1").reshape(2,n)
            prewords=np.frombuffer(ans[1+2*n:1+258*n],"<i4").reshape(2,n,32)
            changed=np.frombuffer(ans[-32-128*n:-32],"<i4").reshape(n,32)
            commits.append([pre[1:].hex(),ans[1+258*n:33+258*n].hex()])
            answers.append((routes,np.concatenate((prewords,changed[None]))))
        check(read(33)==b"Z"+owner,"arbitrary owner return")
        history.append(dict(frame=frame,input=inc.hexdigest(),output=out.hexdigest(),states=commits))
        responses.append(answers)
    check(get(1)==b"F","owner accepted")
    send(mask)
    return history,responses


def arrays(responses):
    return tuple(np.stack([[a[i] for a in frame] for frame in responses]) for i in (0,1))


def seed_bytes(seed):
    data=[]
    for _ in range(4096):
        seed=(1664525*seed+1013904223)&0xffffffff
        data.append(seed)
    return struct.pack("<4096I",*data)


def marked(raw,mask):
    check(len(mask)==8192 and len(raw)==16384,"loan")
    return bytes(x^y for x,y in zip(raw[:8192],mask,strict=True))+raw[8192:]


def pilots():
    rng=np.random.default_rng(51640)
    a=rng.uniform(-.75,.75,(2,3,32,32))
    a[:,1]=a[:,0]+rng.normal(0,.07,a[:,0].shape)
    return a
