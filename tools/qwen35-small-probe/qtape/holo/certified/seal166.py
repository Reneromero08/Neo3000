"""Pinned inputs, executable evidence, anonymous prediction and opening order."""
from hashlib import sha256
from pathlib import Path
import io
import json
import subprocess
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import challenge as d
import port as p
import rig166
import run166
import predict
from port import check

ROOT=d.LAB.parent
CODES="""PLAN.md assemble.py certified.c challenge.py check.c pins.json host_test.py port.py
rig166.py PREFLIGHT.md run166.py predict.py checkwire.py seal166.py judge.py checks.py""".split()
BANKS=dict(commission=["public"],chain=["trace","taps"],mix=["wire","order"],decode=["outputs"])


def sha(b):
    return sha256(b).hexdigest()


def code(name):
    return sha((HERE/name).read_bytes())


def read(f):
    return json.loads(f.read_bytes())


def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)


def seal(rev):
    check(len(rev)==40 and all(k in "0123456789abcdef" for k in rev),"revision")
    git("merge-base","--is-ancestor",rev,"HEAD")
    files=[HERE/n for n in CODES]+[d.file(tag) for tag in ("owners.bin","pilot.json","design.json")]
    files.extend(d.file(k+".json") for k in BANKS)
    files.extend(d.file(n+".npz") for names in BANKS.values() for n in names)
    def pinned(f,c):
        check(not f.is_symlink() and f.read_bytes()==git("show",c+":"+str(f.relative_to(ROOT))),"drift "+f.name)
    for f in files:
        pinned(f,rev)
    for name in ("draw.py","chain.c","guard.h","oracle.py","evaluate.py","guest.json","build.py"):
        pinned(d.PRE/name,"c5401e5")
    for name in ("natural.c","host.c","wire.py","guest.py","build16.py"):
        pinned(HERE.parent/"natural"/name,"c5401e5")
    for f in ("opening.json","results.json"):
        check(not git("ls-tree","--name-only",rev,str(d.file(f).relative_to(ROOT))),"late opening")
    for tag,commit in [("design.json","4317c65"),("commission.json","468c913")]:
        pinned(d.file(tag),commit)
    for src,commit in [("run166.py","468c913"),("certified.c","4317c65"),("predict.py","7e32016")]:
        pinned(HERE/src,commit)


def verify():
    design=read(d.file("design.json"))
    pins=read(HERE/"pins.json")
    pads=d.file("owners.bin").read_bytes()
    check(d.ID==p.ID==design["id"] and d.N==p.N==design["scenes"]==32 and
          design["generator"]==code("challenge.py") and design["draw"]==p.DRAW and
          design["old"]==code("../chain165/draw.py") and sha(pads)==p.PADS==design["owners"] and
          len(pads)==16*8192 and len(set(pads[i:i+8192] for i in range(0,len(pads),8192)))==16,"input design")
    check(pins["certified.elf"]==p.ELF and pins["chain.elf"]==rig166.PRE and
          pins["guest.json"]==code("../chain165/guest.json") and pins["guard.h"]==code("../chain165/guard.h")
          and pins["certified.c"]==code("certified.c") and pins["assemble.py"]==code("assemble.py")
          and rig166.WIRE==code("port.py") and rig166.BASE==code("../natural/guest.py") and
          code("rig166.py")==predict.RIG==run166.RIG and code("run166.py")==predict.LIVE,"controller")
    check(read(d.file("pilot.json"))==dict(state="started",id=p.ID+"-pilot",
          controller=sha(git("show","1b4e75c:"+str((HERE/"rig166.py").relative_to(ROOT))))),"preflight")
    rec={}
    hashes={}
    banks={}
    for name,boots,source in zip(BANKS,[14,26,0,0],["rig166.py","run166.py","predict.py","predict.py"],strict=True):
        f=d.file(name+".json")
        r=rec[name]=read(f)
        hashes[name]=sha(f.read_bytes())
        check(r["controller"]==code(source) and r["id"]==p.ID+"-"+name,"identity "+name)
        z=r["resources"]
        check(z["boots"]==boots and z["minimum_available"]>6<<30 and z["oom"]==z["swap"]==0 and
              0<z["peak"]<z["high_bytes"]==6<<30 and z["max_bytes"]==8<<30 and
              all(int(z["memory_events"][j])==0 for j in ("max","high","oom","oom_kill")),"budget "+name)
        for k in BANKS[name]:
            blob=d.file(k+".npz").read_bytes()
            check(sha(blob)==r[k],"hash "+k)
            with np.load(io.BytesIO(blob),allow_pickle=False) as f:
                obj=banks[k]={n:f[n] for n in f.files}
            check(all(np.isfinite(v).all() for v in obj.values()),"nonfinite "+k)
    a,b,m,y=rec.values()
    check(hashes["commission"]==run166.COMMISSION==b["commission"] and
          hashes["chain"]==m["chain"] and hashes["mix"]==y["mix"] and m["wire"]==y["wire"]
          and b["transport"]==run166.RIG and a["wirecode"]==rig166.WIRE
          and b["source"]==p.DRAW and b["owners"]==p.PADS,"lineage")
    old=lambda tag:json.loads(git("show","c5401e5:lab/neo-infinity-165-20261215-"+tag+".json"))
    previous=old("commission")
    check(a["attached"]==b["attached"] and len(a["attached"])==4 and a["attached"][:3]==previous["attached"]
          and a["attached"][3]["image"]==p.ELF and a["attached"][3]["chain"]==previous["attached"][0]["chain"]
          and pins["standard.elf"]==a["attached"][0]["image"],"V16 compatibility")
    prev=old("chain")
    trace=banks["trace"]
    n=len(trace["back"])
    check(all(b[k]==prev[k] for k in ("masked","worker","public","frame","projector","oracle","calibration","archive"))
          and b["errors"]["max"]<2.e-5 and b["io"]==[dict(mode="holo",cells=262144,
          reads=23464,sent=1537627008,steps=n+8)] and n<=14336,"encoder")
    length=len(trace["x"])
    check(trace["x"].shape==(length,16) and trace["h"].shape==(length,1024)
          and trace["j"].shape==(length,32) and trace["back"].shape==(n,) and
          np.array_equal(np.unique(trace["back"]),np.arange(length)) and
          len(np.unique(trace["x"],axis=0))==length,"observations")
    for k,tag in zip("xhj",("inputs","hidden","projected"),strict=True):
        check(sha(trace[k][trace["back"]].tobytes())==b[tag],"encoder trace "+tag)
    taps=banks["taps"]
    for k,shape in dict(need=(1152,),proposal=(1152,8,32),status=(1152,8),reply=(1152,8,16),
                        terminal=(384,8,32)).items():
        check(taps[k].shape==shape,"shape "+k)
    check(not taps["terminal"][taps["status"][2::3]!=0].any(),"masked terminal")
    order=banks["order"]["order"]
    want=np.vstack((taps["terminal"].reshape(-1,32),np.zeros((1,32))))
    check(np.array_equal(np.sort(order),np.arange(predict.COUNT)) and set(banks["wire"])=={"j"}
          and np.array_equal(want[order],banks["wire"]["j"]),"receiver input")
    prior=old("decode")
    check(all(y[k]==prior[k] for k in ("package","count","fit","decoder","arrays","reference"))
          and y["count"]==43952 and y["rows"]==m["rows"]==predict.COUNT and y["reverse"]
          and max(y["errors"].values())<1.e-11 and y["reference"]==predict.REF and
          m["masked"]==predict.masks(p,"mix") and y["masked"]==predict.masks(p,"decode"),"frozen predictor")
    for name in ("linear","residual"):
        pred=banks["outputs"][name]
        check(pred.shape==(predict.COUNT,16) and sha(pred.tobytes())==y["hashes"][name],"prediction")
    return rec,banks,pads


def open_once(key):
    rev=git("rev-parse","HEAD").decode().strip()
    seal(rev)
    _,_,pads=verify()
    check(sha(key)==read(d.file("design.json"))["key"] and not d.file("opening.json").exists(),"opening")
    raw,_=d.sample(key)
    check(d.design(key,raw,pads)==read(d.file("design.json")),"original draw")
    d.store(d.file("opening.json"),dict(key=key.hex(),seal=rev,design=sha(d.file("design.json").read_bytes())))
    print("sealed before opening",rev)


if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="--open":
        open_once(Path(sys.argv[2]).read_bytes())
    else:
        verify()
        print("role and artifact pins verified")
