from importlib.machinery import SourceFileLoader
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np

SESSION="9ad8da91539f05fa109aeb3a7cdec75d2e7ad4e808f237339e49dd4c5f7ed20b"
src=Path("bin")/("v15-session-"+SESSION[:14])
if src.is_symlink() or hashlib.sha256(src.read_bytes()).hexdigest()!=SESSION:
    raise ValueError("session")
s=type(sys)("session")
SourceFileLoader("session",str(src)).exec_module(s)
c,w,f,br,nn=s.c,s.w,s.f,s.br,s.nn

import struct

check=c.need
witness=c.load("v15-witness","f66ec7c64db6b1f4b9c758b70af53d5e5e98c149c56c1b0c3d209391cfa231f5")
SEAL="a73c33b1cb63956d5e34ed7817c27b334fab66a4545b4fc531c74e32424cd1c7"


def split(x):
    v=np.abs(x[x!=0].astype(float))
    scale=int(np.floor(np.log2(v.min())))-7
    u=np.ldexp(x.astype(float),-scale)
    check(np.array_equal(u,np.trunc(u)) and abs(u).max()<2**52,"operand domain")
    a=u.astype(np.int64)
    parts=[]
    while np.any(a):
        parts.append(np.sign(a)*(abs(a)%128))
        a=np.sign(a)*(abs(a)//128)
    return u.astype(np.int64).astype(object),parts,scale


def quantize(x):
    mx=float(np.abs(x).max())
    exponent=int(np.floor(np.log2(mx)))+1-26 if mx else -26
    exact=np.ldexp(x.astype(float),-exponent)
    check(np.array_equal(exact,np.rint(exact)) and abs(exact).max()<=2**26,"lossy operand")
    return exact.astype("<i4").tobytes(),exponent


def packet(a,b,seed):
    # Two independent columns at a time, no SVD factors or target state.
    left=np.empty_like(b)
    left[:,0::2]=b[:,0::2]+b[:,1::2]
    left[:,1::2]=b[:,0::2]-b[:,1::2]
    right=np.zeros((16,16))
    for i in range(0,16,2):
        right[i:i+2,i:i+2]=[[.5,.5],[.5,-.5]]
    chunks,exponents=zip(*[quantize(t) for t in (left.T,right.T,a)])
    vec=struct.pack("<8I",0x3531454e,1,16,1024,16,16,0,0)+b"".join(chunks)
    hdr=struct.pack("<8s4I32s2I",b"HOLO140",1,57,0,len(vec),hashlib.sha256(vec).digest(),seed,0)
    return c.sha(hdr+vec),sum(exponents)


def derive(reader):
    meta=b"".join(reader.read_at(i,min(2**20,10961696-i)) for i in range(0,10961696,2**20))
    name=b"qwen35.attention.layer_norm_rms_epsilon"
    pos=meta.index(name)+len(name)
    kind,eps=struct.unpack_from("<If",meta,pos)
    check(kind==6 and 0<eps<1.e-4,"eps")

    def tensor(name,dims,kind,size):
        key=struct.pack("<Q",len(name))+name
        check(meta.count(key)==1,"unique tensor")
        fields=struct.unpack_from("<I"+"Q"*len(dims)+"IQ",meta,meta.index(key)+len(key))
        check(fields[:-1]==(len(dims),*dims,kind),"descriptor")
        return reader.read_at(len(meta)+fields[-1],size)
    norm=tensor(b"blk.0.attn_norm.weight",(1024,),0,4096)
    raw=tensor(b"blk.0.ssm_beta.weight",(1024,16),30,32768)
    weight=(np.frombuffer(raw,"<u2").astype("<u4")<<16).view("<f4").reshape(16,1024).T
    g=c.objects(np.random.default_rng(151557),32)
    x=c.sensor(g,"A")
    mean=(np.cumsum(x*x,dtype=np.float64,axis=1)[:,[-1]]/1024).astype("<f4")
    scale=np.float32(1.)/np.sqrt(mean+np.float32(eps))
    rms=x*scale*np.frombuffer(norm,"<f4")
    words=rms.view("<u4")
    hi=words>>16
    lo=words&65535
    up=(lo>32768)|((lo==32768)&(hi%2==1))
    rounded=((hi+up.astype("<u4"))<<16).view("<f4")
    u,parts,xp=split(rounded)
    v,factors,wp=split(weight)
    ops=[packet(block,b,k) for k in (17,0xDEADBEEF) for a in parts for b in factors
         for block in (a[:16],a[16:])]
    result=witness.nearest(u@v,xp+wp)
    return dict(subjects=c.digest(g),inputs=c.digest(x),pre=c.digest(rms),rounded=c.digest(rounded),
                tensor=c.sha(raw),beta=c.digest(result)),ops,c.sha(norm),eps


def main(role,controller):
    _,rig,_,_=c.host(controller,"v15-source_check",__file__)
    check(role=="source_check","role")
    start=time.monotonic()
    rig.open_archive()
    derived,ops,norm,eps=derive(rig.reader)
    stats=rig.close()
    print("derived",len(ops),derived["beta"],flush=True)
    # Only now open the sealed reference outputs and packet commitments.
    ref=json.loads(witness.read(c.HOME/(s.ID+"-beta.json"),SEAL))
    for key,digest in derived.items():
        check(ref[key]==digest,key)
    for i,(h,e) in enumerate(ops,14):
        check(ref["packets"][i]==h and ref["scales"][i]["scale"]==e,"OP57 operands")
    check(len(ops)==64 and ref["arms"]["radix"]["gate"]["digest"]==derived["beta"],"gate")
    s.finish(rig,s.claim(rig,role),role,start,controller=controller,source=SEAL,derived=derived,
             norm=norm,epsilon=eps,packets=len(ops),archive=stats["archive"],
             peak=stats["peak"],minimum_available=stats["minimum_available"],swap=0,oom=0)


if __name__=="__main__":
    main(*sys.argv[1:])
