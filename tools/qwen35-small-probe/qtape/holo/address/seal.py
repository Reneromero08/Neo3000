"""Evidence graph. Check Git custody and all content pins before opening."""
import io
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import material as m
import encode
import memory
import port_read
import tap
import protocol as pr

ROOT=m.old.LAB.parent
ROLES=("engineering","encode","memory","read","mix","decode")
BANKS={"encode":["writes","control","vectors"],"memory":["reads"],
       "read":["routed"],"mix":["wire","order"],"decode":["outputs"]}
FILES=["design.json",*(r+".json" for r in ROLES),*(t+".npz" for v in BANKS.values() for t in v)]
SOURCES=["PLAN.md","DIAGNOSTICS.md","build.json","tap_build.py","tap.py","material.py",
         "protocol.py","encode.py","memory.py","port_read.py","seal.py","score_address.py","audit.py"]


def need(test,why):
    if not test:
        raise ValueError(why)


def dig(x):
    return m.sha(np.ascontiguousarray(x).tobytes())


def load(p):
    return json.loads(p.read_bytes())


def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)


def custody(rev):
    need(len(rev)==40 and all(ch in "0123456789abcdef" for ch in rev),"seal commit")
    subprocess.run(["git","merge-base","--is-ancestor",rev,"HEAD"],cwd=ROOT,check=True)
    paths=[m.file(k) for k in FILES]+[m.HERE/k for k in SOURCES]
    for p in paths:
        rel=p.relative_to(ROOT).as_posix()
        need(not p.is_symlink() and git("show",rev+":"+rel)==p.read_bytes(),"unsealed "+rel)
    tree=git("ls-tree","-r","--name-only",rev,"lab/"+m.ID+"-opening.json")
    need(not tree,"seal after key")


def verify():
    f=m.file
    digest=lambda k:m.sha(f(k).read_bytes())
    code=lambda k:m.sha((m.HERE/(k+".py")).read_bytes())
    d=load(f("design.json"))
    rec={r:load(f(r+".json")) for r in ROLES}
    eng,n,h,r,s,y=[rec[k] for k in ROLES]
    need(d["name"]==tap.ID==m.ID and m.N==pr.N==192 and d["dataset"]==m.old.DATA and
         d["design"]==code("material") and d["source"]==encode.SOURCE==n["source"],"design")
    for role,c in zip(ROLES,["tap","encode","memory","port_read","port_read","port_read"],strict=True):
        obj=rec[role]
        cfg=obj["resources"]
        need(obj["controller"]==code(c) and obj["id"]==tap.ID+"-"+role,"source "+role)
        need(cfg["boots"]==cfg["swap"]==cfg["oom"]==0 and
             cfg["peak"]<cfg["high_bytes"]==6<<30 and cfg["max_bytes"]==8<<30 and
             cfg["minimum_available"]>6<<30 and int(cfg["memory_events"]["oom_kill"])==0,"resource")
    for role in ("read","mix","decode"):
        need(rec[role]["masked"]==port_read.masks(tap.ID,encode.SOURCE,role),"masks")
    need("bin/g-addressx-"+encode.SOURCE[:14] in h["masked"] and
         "relay/neo-janchors-20261215-fit.npz" in h["masked"],"memory masks")
    need(n["pilot"]==encode.PILOT==digest("engineering.json") and
         h["encode"]==r["encode"]==digest("encode.json") and r["memory"]==digest("memory.json") and
         s["read"]==digest("read.json") and y["mix"]==digest("mix.json") and y["wire"]==s["wire"],
         "lineage")
    build=load(m.HERE/"build.json")
    need(h["worker"]==tap.TAP==eng["worker"]==build["artifacts"]["motion"] and
         build["tap_builder"]==code("tap_build") and h["port"]==n["port"]==code("tap")==encode.PORT and
         n["protocol"]==h["protocol"]==encode.PROTOCOL==code("protocol") and
         code("memory")==port_read.MEM and code("encode")==memory.ENC,"executable")
    prior=load(m.old.path("native.json"))
    need(n["worker"]==prior["worker"] and n["frame"]==prior["frame"] and
         n["public"]==8 and n["projection"]["max"]<2e-5,"frozen frame")
    need(h["passed"] and max(h["maxima"])<2e-5 and len(h["checks"])==8,"tap witness")
    for record,nstep in ((eng,17),(n,4040),(h,8544)):
        log,=record["io"]
        need(log==dict(reads=23464,bytes=1537627008,steps=nstep) and
             record["archive"]["archive"]==prior["archive"]["archive"],"model IO")
    prev=load(m.old.path("decode.json"))
    need(all(y[k]==prev[k] for k in ("arrays","fit","package","count","decoder","reference")) and
         y["count"]==43952 and y["reverse"] and max(y["errors"].values())<1e-11 and
         y["rows"]==71*pr.N,"receiver")
    banks={}
    for role,tags in BANKS.items():
        for tag in tags:
            data=f(tag+".npz").read_bytes()
            need(m.sha(data)==rec[role][tag],"archive "+tag)
            with np.load(io.BytesIO(data),allow_pickle=False) as z:
                banks[tag]={k:z[k] for k in z.files}
            need(all(np.isfinite(z).all() for z in banks[tag].values()),"nonfinite")
    w,control,reads=(banks[k] for k in ("writes","control","reads"))
    need(np.array_equal(w["keys"],reads["keys"]) and np.array_equal(w["first"],reads["first"])
         and np.array_equal(eng["gates"],reads["gates"]),"schedule")
    need(dig(np.concatenate([w["values"],control["implicit"]],axis=1))==n["integer"]
         and dig(banks["vectors"]["h"])==n["hidden"],"encoder")
    need(reads["states"].shape==(1536,32) and
         all(val==bytes(reads["states"][i*8+6]).hex() for i,_,val in h["checks"]),"zero cue")
    replay=port_read.read(pr,reads)
    for k,z in replay.items():
        need(np.allclose(z,banks["routed"][k],atol=2.e-7,rtol=1.e-7),"read replay")
    order=banks["order"]["order"]
    need(np.array_equal(np.sort(order),np.arange(71*pr.N)),"permutation")
    wire=port_read.assemble(pr,w,control,banks["routed"])
    need(np.allclose(wire[order],banks["wire"]["j"],atol=2e-10,rtol=1e-10),"wire")
    for head in ("linear","residual"):
        out=banks["outputs"][head]
        need(out.shape==(pr.N*71,16) and dig(out)==y["hashes"][head],"response")
    return d,rec,banks


def opened(raw,key,d):
    need(m.sha(key)==d["key"],"key commitment")
    x,t=m.build(key,raw)
    need(dig(x)==d["source"] and dig(t)==d["labels"],"draw")
    return x,t


if __name__=="__main__":
    d,_,_=verify()
    rev=git("rev-parse","HEAD").decode().strip()
    custody(rev)
    if len(sys.argv)==3:
        key=Path(sys.argv[2]).read_bytes()
        opened(Path(sys.argv[1]).read_bytes(),key,d)
        m.old.write(m.file("opening.json"),dict(key=key.hex(),seal=rev,design=m.sha(m.file("design.json").read_bytes())))
        print("opened after",rev)
    else:
        print("sealed",rev)
