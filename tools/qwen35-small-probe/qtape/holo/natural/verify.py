"""Reconstruct the UART transcript from the exact table, independently of C."""
from hashlib import sha256
from pathlib import Path
import struct
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import custody as c
from custody import d,w,check,sha
import test_leaf as host


def packet(op,body,seed):
    return struct.pack("<8s4I32sII",b"HOLO140",1,op,0,len(body),sha256(body).digest(),seed,0)+body


def rank(keys):
    # Independent linear basis with the highest column first.
    matrix={}
    for k in keys:
        v=sum(((int(x)>>b)&1)<<(j+32*b) for j,x in enumerate(k) for b in (0,1))
        while v:
            bit=v.bit_length()-1
            if bit not in matrix:
                matrix[bit]=v
                break
            v^=matrix[bit]
    return len(matrix)


def replay(event,frames,n,seed,pad,bank,names,error=0,exe=None):
    check(event["seed"]==seed and event["fault"]==error and event["width"]==n,"setup")
    raw=w.seed_bytes(seed)
    live=w.marked(raw,pad)
    owner=sha256(live).digest()
    check(owner.hex()==event["owner"]!=sha(raw),"origin")
    config=struct.pack("<5I",0x3436314e,1,n,len(frames),error if error<=2 else 0)
    want=dict(opcode=164,initrd_sha256=sha(packet(164,config,seed)),
              sha_tape_before=sha(raw),sha_tape_after=sha(raw),tape_restored_exact=True,
              loans=0 if error else len(frames),checks=0 if error else 2*len(frames),
              error=[0,2,8,3,4,5,6][error])
    check(event["receipt"]==want and len(event["history"])==len(frames),"completion")
    if exe is not None:
        host.EXE=exe
        host.run(raw,pad,n,frames,error)
    words=0
    input_bytes=output_bytes=0
    for (f,scene),log in zip(frames,event["history"],strict=True):
        inc=sha256()
        replies=sha256()
        start,actions=w.prepare(scene,n,f,error)
        inc.update(start)
        input_bytes+=len(start)
        marks=[]
        for i,(writes,cues) in enumerate(actions):
            inc.update(writes+cues)
            input_bytes+=len(writes+cues)
            labels,vals,digests=host.expected(scene,n,f,i,live)
            h,z=map(bytes.fromhex,digests)
            check(h!=z and h!=owner and z!=owner,"state")
            replies.update(b"H"+h)
            output_bytes+=33
            if error:
                check(error==2,"unexpected response")
                break
            keys,x,s=w.inputs(scene,n,f)
            check(rank(keys[0])==n and np.array_equal(labels[0],w.probes(n,s,i)[0]),"rank or exact route")
            routes=bank[names[0]][f,i]
            measured=bank[names[1]][f,i]
            check(routes.dtype==np.uint8 and measured.dtype==np.dtype("<i4")
                  and np.array_equal(routes,labels) and np.array_equal(measured,vals),"table mismatch")
            check(np.array_equal(measured[2],x[labels[0]^1]),"exchange")
            payload=b"Y"+labels.astype("u1").tobytes()+vals[:2].tobytes()+z+vals[2].tobytes()+h
            replies.update(payload)
            output_bytes+=len(payload)
            words+=vals.size
            marks.append(digests)
        replies.update(b"Z"+owner)
        output_bytes+=33
        check(log==dict(frame=f,input=inc.hexdigest(),output=replies.hexdigest(),states=marks),"serial replay")
    return np.array([words,input_bytes,output_bytes],dtype=np.int64)


def audit(scenes,r,b,exe=None):
    for attach in r["tape"]["attached"]:
        check(attach["chain"]["initrd_sha256"]==sha(packet(60,c.g.chain()[0],164)),"OP60 packet")
    pilots=r["commission"]["events"]
    check(len(pilots)==8,"pilot count")
    for i,error in enumerate((0,0,1,2,3,4,5,6)):
        n=32 if i==0 else 4 if i==1 else 8
        pad=sha256(bytes([i])).digest()*256
        frames=list(enumerate(w.pilots()[:1 if error else 2]))
        replay(pilots[i],frames,n,17,pad,b["pilot"],("r"+str(n),"v"+str(n)),error,exe)
    events=r["tape"]["events"]
    check(len(events)==32,"guest boots")
    pads=d.file("owners.bin").read_bytes()
    check(len(pads)==16384 and pads[:8192]!=pads[8192:],"owner diversity")
    taps=b["taps"]
    check(len(taps)==16,"taps")
    counts=np.zeros(3,dtype=np.int64)
    j=loans=0
    for s,seed in enumerate(w.SEEDS):
        for n in w.SIZES:
            for name,shape in (("v",(3,n,32)),("r",(2,n))):
                arr=taps[f"{name}{s}_{n}"]
                check(arr.shape==(d.N,2)+shape and np.array_equal(arr,taps[f"{name}0_{n}"]),"origin drift")
            names=(f"r{s}_{n}",f"v{s}_{n}")
            for lo in range(0,d.N,w.BATCH):
                frames=list(enumerate(scenes[lo:lo+w.BATCH],lo))
                counts+=replay(events[j],frames,n,seed,pads[s*8192:(s+1)*8192],taps,names,exe=exe)
                j+=1
                loans+=len(frames)
    words,ingress,egress=map(int,counts)
    check(loans==384 and words==2*48*60*2*3*32,"all cases")
    return dict(loans=loans,writes=loans*8192,synthetic_writes=loans*8192-2*48*60*3//2,
                qwen_writes=2*48*60*3//2,checkpoints=2*loans,words=words,
                ingress_bytes=ingress,egress_bytes=egress,fixture_bytes=32*2*8192,
                tape_bytes=16384,borrowed=8192,saved_projection_bytes=[n*128 for n in w.SIZES],
                leaf_static=6720,resident_snapshot=16384,full_word_match=True,
                rank=True,exchange=True,inverse=True,failures_refused=6,owners_equal_outputs=True)


if __name__=="__main__":
    meta,r,h,b=c.verify()
    xs=c.scenes(b,Path(sys.argv[1]).read_bytes())
    print(audit(xs,r,b,Path(sys.argv[2]).resolve() if len(sys.argv)>2 else None))
