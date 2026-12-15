"""Reconstruct eight canonical pulse receipts on CatCAS before opening the originals.

No guest, model worker, hidden outputs or captured activations as inputs.
"""
import hashlib
import json
from pathlib import Path
import struct
import sys
from types import ModuleType

import numpy as np

SOURCE="neo-guarded-pulse-20261215"
TRIAL="ad2faeee342532cbde1b36a9ace13cc28cf5e63aa1adcea6a6bf53b36bc33558"
SEAL="b405e632b6bc1991a3e6dbaaf43a820949f59e2c1954a8dee7560ce10a703d50"
RUNTIME="4f9a34547ba56966eb80b1649f5a653d4ec4409b66aed37ba7e6d263843961fb"
PIPE="c7f8fcddefb594ba3879df43fa8880d5b6e184695cc9626d51b3961d61fdafd9"
IMAGE="2e0ef4c2d37f08cd36a11bee86fec35f5c5defc030369d0a6c050ba47f221356"
SCHEDULE={"A":(False,17),"B":(False,17),"reseed":(False,0xdeadbeef),"repair":(True,17)}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def rounded(v):
    bits=np.ascontiguousarray(v,"<f4").view("<u4")
    hi,lo=bits>>16,bits&65535
    return (hi+((lo>32768)|((lo==32768)&((hi&1)==1)))).astype("<u2")


def tape(seed):
    output=bytearray()
    for _ in range(4096):
        seed=(1664525*seed+1013904223)&0xffffffff
        output.extend(seed.to_bytes(4,"little"))
    return sha(output)


def frame(x,w,k,repair,seed):
    header=struct.pack("<8I",0x3148434e,1,len(x),len(w),4 if repair else 0,7,x.shape[1],0)
    body=header+x.tobytes()+w.tobytes()+k.tobytes()
    return struct.pack("<8s4I32s2I",b"HOLO140",1,161,0,len(body),
                       hashlib.sha256(body).digest(),seed,0)+body


def predict(p,activate,x,w,k,repair,seed):
    raw=frame(x,w,k,repair,seed)
    stages=p.emulate(x,w,k,"live",7,activate)
    h=tape(seed)
    msg=dict(opcode=161,initrd_sha256=sha(raw),sha_tape_before=h,sha_tape_after=h,
             tape_restored_exact=True,error=0,repaired=int(repair),
             stages=[p.stage(v) for v in stages],activation=stages[-1].tobytes().hex())
    payload=json.dumps(msg,separators=(",",":"),sort_keys=True,allow_nan=False).encode()
    return raw,dict(packet=sha(raw),bytes_in=len(raw),receipt=sha(payload),receipt_bytes=len(payload),
                    activation=sha(stages[-1].tobytes()),stages=msg["stages"],tape=h,returned=h,
                    repairs=int(repair),seed=seed,error=0,lane=7,mode="guarded" if repair else "live")


def read(file,digest):
    if not file.is_file() or file.is_symlink():
        raise ValueError("regular file required")
    raw=file.read_bytes()
    if sha(raw)!=digest:
        raise ValueError("identity")
    return raw


def main(mode,controller):
    file=Path("bin")/("g-runtime-"+RUNTIME[:14])
    api=ModuleType("runtime")
    exec(compile(read(file,RUNTIME),str(file),"exec"),api.__dict__)
    api.need(mode=="verify" and api.pin("g-rebuild_pulse",controller).resolve()==Path(__file__).resolve(),
             "controller")
    rig=api.Rig()
    p=api.load("g-pipeline",PIPE)
    ext=api.load("g-external",p.EXTERNAL)
    math=api.load("g-check_words",p.MATH)
    c=rig.session.c
    attempt=api.Attempt(rig,SOURCE+"-witness",controller)
    attempt.record["guest"]=IMAGE
    rig.open_archive()
    meta=ext.metadata(rig.reader)
    wc=ext.tensor(api,rig.reader,meta,b"blk.0.attn_qkv.weight",(1024,6144),30,6144*2048)
    kc=ext.tensor(api,rig.reader,meta,b"blk.0.ssm_conv1d.weight",(4,6144),0,6144*16)
    w=np.frombuffer(wc,"<u2").reshape(6144,1024)
    k=np.frombuffer(kc,"<f4").reshape(6144,4)
    rows=[]
    for seed in (167407,167408):
        camera=c.sensor(c.objects(np.random.default_rng(seed),9),"A")
        for tag,(repair,initial) in SCHEDULE.items():
            rig.room()
            x=camera[[0,1,2,8 if tag=="B" else 3,4,5,6,7]]
            norm=ext.normalize(api,rig.reader,meta,x)
            raw,record=predict(p,math.activation,rounded(norm),w,k,repair,initial)
            rows.append((seed,tag,sha(x.tobytes()),sha(norm.tobytes()),record,raw))
    archive=rig.close_archive()
    print("reconstructed eight receipts",sha(api.encode([v[4] for v in rows])),flush=True)
    # First access to the original predictions, results and packet store.
    r=json.loads(read(Path("relay")/(SOURCE+".json"),TRIAL))
    f=json.loads(read(Path("relay")/(SOURCE+"-predictions.json"),SEAL))
    api.need(f["id"]==r["id"]==SOURCE and f["archive"]==archive["archive"] and
             f["image"]==r["guest"]==IMAGE and r["predictions"]==SEAL and
             f["tensors"]==[sha(wc),sha(kc)] and rig.boots==0,"binding")
    verified=[]
    for seed,name,x,norm,a,raw in rows:
        panel=f["panels"][seed-167407]
        old=panel["arms"][name]
        origin="B" if name=="B" else "A"
        packet=read(Path("runs")/("v12-"+old["packet"]+".holo"),old["packet"])
        fields=[key for key in a if old[key]!=a[key]]
        if packet!=raw:
            fields.append("binary")
        if panel["seed"]!=seed or x!=panel["inputs"][origin]["all"] or norm!=panel["norm"][origin]:
            fields.append("source")
        verified.append(dict(seed=seed,arm=name,packet=a["packet"],receipt=a["receipt"],mismatches=fields))
    attempt.finish(runtime=RUNTIME,pipeline=PIPE,source=TRIAL,predictions=SEAL,
                   archive=archive,verified=verified,exact=not any(v["mismatches"] for v in verified))


if __name__=="__main__":
    main(*sys.argv[1:])
