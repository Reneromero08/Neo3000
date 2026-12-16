"""Git-bound provenance. No remote operations or prediction changes."""
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import chain
import draw as d
import oracle
import protocol as p
import remote
import receive
from protocol import check

ROOT=d.LAB.parent
BANKS=dict(commission=["pilot"],chain=["trace"],mix=["order","wire"],decode=["outputs"])
SOURCES="PLAN.md build.py chain.c chain.py draw.py guest.json host.c oracle.py protocol.py remote.py receive.py evidence.py evaluate.py test.py bounds.py".split()
PRE="neo-infinity-164-20261215-"


def sha(x):
    return sha256(x).hexdigest()


def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)


def read(f):
    return json.loads(f.read_bytes())


def code(name):
    return sha((HERE/name).read_bytes())


def seal(rev):
    check(len(rev)==40 and all(x in "0123456789abcdef" for x in rev),"revision")
    git("merge-base","--is-ancestor",rev,"HEAD")
    files=[d.file(k+".json") for k in BANKS]+[d.file("design.json"),d.file("owners.bin")]
    files.extend(d.file(tag+".npz") for tags in BANKS.values() for tag in tags)
    files.extend(HERE/k for k in SOURCES)
    for f in files:
        check(not f.is_symlink() and f.read_bytes()==git("show",rev+":"+str(f.relative_to(ROOT))),"seal "+f.name)
    for tag in ("opening.json","results.json"):
        check(not git("ls-tree","--name-only",rev,str(d.file(tag).relative_to(ROOT))),"late opening")
    for name in ("natural.c","host.c","wire.py","guest.py"):
        f=HERE.parent/"natural"/name
        check(f.read_bytes()==git("show","39e20e8:"+str(f.relative_to(ROOT))),"dependency "+name)


def verify():
    meta=read(d.file("design.json"))
    pins=read(HERE/"guest.json")
    check(meta["id"]==d.NAME==p.ID and meta["n"]==p.N==d.N==32
          and meta["operands"]==p.DRAW and meta["sampler"]==code("draw.py"),"draw")
    check(pins["chain.elf"]==p.ELF and pins["natural.c"]==code("../natural/natural.c")
          and pins["chain.c"]==code("chain.c") and pins["build.py"]==code("build.py")
          and code("../natural/guest.py")==remote.OLD and code("protocol.py")==remote.WIRE
          and code("remote.py")==chain.REMOTE and code("chain.py")==receive.CHAIN,"code")
    check(sha(d.file("owners.bin").read_bytes())==p.PADS,"owners")
    rec={}
    hashes={}
    banks={}
    for role,boots,controller in zip(BANKS,[11,24,0,0],
                                      ["remote.py","chain.py","receive.py","receive.py"],strict=True):
        f=d.file(role+".json")
        o=rec[role]=read(f)
        hashes[role]=sha(f.read_bytes())
        z=o["resources"]
        check(o["id"]==p.ID+"-"+role and o["controller"]==code(controller),"receipt "+role)
        check(z["boots"]==boots and z["minimum_available"]>6<<30 and z["oom"]==z["swap"]==0 and
              0<z["peak"]<z["high_bytes"]==6<<30 and z["max_bytes"]==8<<30 and
              all(int(z["memory_events"][j])==0 for j in ("oom","oom_kill","high","max")),"budget "+role)
        for name in BANKS[role]:
            data=d.file(name+".npz").read_bytes()
            check(sha(data)==o[name],name)
            with np.load(io.BytesIO(data),allow_pickle=False) as f:
                banks[name]={k:f[k] for k in f.files}
            check(all(np.isfinite(x).all() for x in banks[name].values()),"finite "+name)
    a,b,m,y=rec.values()
    check(hashes["commission"]==chain.PILOT==b["commission"] and hashes["chain"]==m["chain"]
          and hashes["mix"]==y["mix"] and m["wire"]==y["wire"] and b["source"]==p.DRAW
          and b["owners"]==p.PADS and b["transport"]==chain.REMOTE and a["wirecode"]==remote.WIRE,"lineage")
    old=lambda name:json.loads(git("show","39e20e8:lab/"+PRE+name+".json"))
    previous=old("commission")
    check(a["attached"]==b["attached"] and len(a["attached"])==3 and a["attached"][:2]==previous["attached"]
          and b["attached"][2]["image"]==p.ELF and b["attached"][2]["chain"]==previous["attached"][0]["chain"]
          and pins["standard.elf"]==a["attached"][0]["image"],"OP60")
    old_model=old("encode")
    check(all(b[k]==old_model[k] for k in ("projector","oracle","frame","worker","calibration","public","archive"))
          and b["io"]==[dict(cells=262144,mode="holo",reads=23464,sent=1537627008,steps=7176)]
          and b["errors"]["max"]<2.e-5 and b["masked"]==old_model["masked"][:2],"model")
    old_fit=old("decode")
    check(all(y[k]==old_fit[k] for k in ("arrays","count","package","fit","decoder","reference"))
          and y["count"]==43952 and y["reverse"] and max(y["errors"].values())<1.e-11 and
          y["rows"]==m["rows"]==receive.ROWS and y["masked"]==receive.masks(p,"decode")
          and m["masked"]==receive.masks(p,"mix"),"fit")
    t=banks["trace"]
    check(np.array_equal(np.unique(t["back"]),np.arange(len(t["x"]))) and
          t["back"].shape==(7168,) and t["x"].shape[1:]==(16,) and t["h"].shape[1:]==(1024,) and
          t["j"].shape[1:]==(32,) and len(t["x"])==len(t["h"])==len(t["j"]),"trace layout")
    for key,tag in zip("xhj",("inputs","hidden","projected"),strict=True):
        check(sha(t[key][t["back"]].tobytes())==b[tag],"trace "+key)
    order=banks["order"]["order"]
    check(np.array_equal(np.sort(order),np.arange(1537)) and set(banks["wire"])=={"j"} and
          np.array_equal(receive.endpoints(t)[order],banks["wire"]["j"]),"final rows only")
    for name in ("residual","linear"):
        z=banks["outputs"][name]
        check(z.shape==(1537,16) and sha(z.tobytes())==y["hashes"][name],"outputs")
    return rec,banks


def open_once(key):
    rev=git("rev-parse","HEAD").decode().strip()
    seal(rev)
    verify()
    check(sha(key)==read(d.file("design.json"))["key"],"wrong key")
    data,_=d.sample(key)
    check(d.design(key,data)==read(d.file("design.json")),"input commitment")
    d.store(d.file("opening.json"),dict(key=key.hex(),seal=rev,design=sha(d.file("design.json").read_bytes())))
    print("opened",rev)


if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="--open":
        open_once(Path(sys.argv[2]).read_bytes())
    else:
        verify()
        print("provenance verified")
