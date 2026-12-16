"""Bind blind material to the checked Git seal before revealing any assignment."""
import io
import json
from pathlib import Path
import subprocess
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import encode_values as enc
import native
import oracle
import receive_rows as reader
import run_memory as memory
import stream
import transport as uart
import draw
from oracle import check

ROOT=draw.old.LAB.parent
HERE=draw.HERE
ROLES=dict(pilot="native.py",commission="transport.py",encode="encode_values.py",
           native="run_memory.py",tape="run_memory.py",mix="receive_rows.py",decode="receive_rows.py")
ARCHIVES=dict(encode=("vectors","values"),native=("parity",),tape=("taps",),
              mix=("order","wire"),decode=("outputs",))
NAMES=["design.json",*(k+".json" for k in ROLES),*(k+".npz" for keys in ARCHIVES.values() for k in keys)]
SOURCES=set(ROLES.values())|{"stream.c","stream.py","guest_build.py","guest.json","native_build.py",
                      "native.json","draw.py","PLAN.md","oracle.py","custody.py","adjudicate.py"}


def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)


def read(p):
    return json.loads(p.read_bytes())


def seal(rev):
    check(len(rev)==40 and all(k in "0123456789abcdef" for k in rev),"seal")
    subprocess.run(["git","merge-base","--is-ancestor",rev,"HEAD"],cwd=ROOT,check=True)
    for p in [draw.file(k) for k in NAMES]+[HERE/k for k in sorted(SOURCES)]:
        check(not p.is_symlink() and p.read_bytes()==git("show",rev+":"+p.relative_to(ROOT).as_posix()),
              "unsealed "+p.name)
    check(not git("ls-tree","-r","--name-only",rev,"lab/"+draw.ID+"-opening.json"),"late seal")


def digest(a):
    return draw.sha(np.ascontiguousarray(a).tobytes())


def code(path):
    return draw.sha((HERE/path).read_bytes())


def verify():
    f=draw.file
    d=read(f("design.json"))
    r={k:read(f(k+".json")) for k in ROLES}
    h={k:draw.sha(f(k+".json").read_bytes()) for k in ROLES}
    x=read(HERE/"guest.json")
    w=read(HERE/"native.json")
    check(d["id"]==native.NAME==draw.ID and d["sampler"]==code("draw.py") and
          d["sha"]["images"]==enc.X and d["sha"]["schedule"]==enc.SCHEDULE and
          d["dataset"]==draw.old.DATA and d["frames"]==stream.N==draw.N==128,"material")
    check(x["stream.c"]==code("stream.c") and x["guest_build.py"]==code("guest_build.py")
          and x["stream.elf"]==uart.GUEST and w["source"]==code("native_build.py") and
          w["artifacts"]["motion"]==native.WORKER and
          w["graph"]==read(HERE.parent/"address/build.json")["graph"],"builds")
    check(code("native.py")==uart.NATIVE and code("transport.py")==enc.TRANSPORT and
          code("stream.py")==enc.STREAM and code("encode_values.py")==memory.ENC and
          code("run_memory.py")==reader.MEM,"dependency code")
    for role,path in ROLES.items():
        rec=r[role]
        check(rec["controller"]==code(path) and rec["id"]==draw.ID+"-"+role,"controller "+role)
        info=rec["resources"]
        check(info["boots"]==dict(commission=8,tape=36).get(role,0) and info["oom"]==info["swap"]==0
              and info["minimum_available"]>6<<30 and info["peak"]<info["high_bytes"]==6<<30
              and info["max_bytes"]==8<<30 and all(int(info["memory_events"][k])==0
              for k in ("oom","oom_kill","max")),"safety")
    p,b,z,q,g,m,y=(r[k] for k in ROLES)
    check(p["worker"]==q["worker"]==native.WORKER and p["gap"]<2.e-5 and
          h["pilot"]==enc.PILOT==z["pilot"] and h["commission"]==enc.COMMISSION==z["commission"],"pilot")
    check(b["worker"]==g["module"]==uart.GUEST and g["registry"]==b["registry"] and
          g["guest"]==b["guest"]==x["mixed.elf"],"guest")
    for event,seed,fault in zip(b["events"],[17,uart.DARK,17,17,17],[0,0,7,2,9],strict=True):
        oracle.check_receipt(event,1 if fault else 2,8 if fault else 512,seed,fault)
    prev=read(draw.prior.file("encode.json"))
    check(z["projector"]==enc.ROW and z["oracle"]==enc.REPLAY and z["frame"]==prev["frame"]
          and z["calibration"]==prev["calibration"] and z["public"]==8 and z["source"]==enc.X
          and z["errors"]["max"]<2.e-5 and z["masked"]==["relay/neo-janchors-20261215-fit.npz",
              "bin/g-mpnet-78c0197b6159d9","bin/g-usched-"+enc.SCHEDULE[:14]],"projection")
    for obj,steps in ((p,528),(z,1032),(q,8320)):
        entry,=obj["io"]
        check(entry["reads"]==23464 and entry.get("bytes",entry.get("sent"))==1537627008 and
              entry["steps"]==steps and obj["archive"]["archive"]==prev["archive"]["archive"],"archive IO")
    for role in ("native","tape"):
        obj=r[role]
        check(obj["masked"]==memory.masks(draw.ID,enc.X,role) and obj["schedule"]==enc.SCHEDULE
              and obj["protocol"]==enc.STREAM and obj["encode"]==h["encode"],"isolation "+role)
    for role in ("mix","decode"):
        check(r[role]["masked"]==reader.masks(draw.ID,enc.X,enc.SCHEDULE,role),"isolation "+role)
    check(all(m[k]==h[k] for k in ("encode","native","tape")) and y["mix"]==h["mix"] and
          y["wire"]==m["wire"],"lineage")
    previous=read(draw.prior.file("decode.json"))
    check(all(y[k]==previous[k] for k in ("fit","decoder","package","reference","count","arrays"))
          and y["reference"]==reader.REF and y["count"]==43952 and
          y["rows"]==reader.ROWS and y["reverse"] and max(y["errors"].values())<1.e-11,"receiver")
    bank={}
    for role,names in ARCHIVES.items():
        for k in names:
            data=f(k+".npz").read_bytes()
            check(draw.sha(data)==r[role][k],"evidence "+k)
            with np.load(io.BytesIO(data),allow_pickle=False) as arr:
                bank[k]={j:arr[j] for j in arr.files}
            check(all(np.isfinite(a).all() for a in bank[k].values()),"finite")
    check(z["hidden"]==digest(bank["vectors"]["h"]) and z["projected"]==digest(bank["values"]["j"]),
          "encoded")
    order=bank["order"]["order"]
    check(np.array_equal(np.sort(order),np.arange(reader.ROWS)),"permutation")
    rows=reader.arrange(stream,bank["values"]["j"],bank["taps"],bank["parity"]["out"])
    check(digest(rows[order])==digest(bank["wire"]["j"]),"wire")
    for k in ("linear","residual"):
        pred=bank["outputs"][k]
        check(digest(pred)==y["hashes"][k] and pred.shape==(reader.ROWS,16),"predictions")
    return d,r,h,bank


def challenge(d,key,raw):
    check(draw.sha(key)==d["key"],"key hash")
    sample=draw.sample(key,raw)
    check({k:draw.sha(v) for k,v in draw.blobs(*sample).items()}==d["sha"],"materials")
    return sample


if __name__=="__main__":
    revision=git("rev-parse","HEAD").decode().strip()
    seal(revision)
    d,_,_,_=verify()
    if len(sys.argv)==3:
        key=Path(sys.argv[2]).read_bytes()
        challenge(d,key,Path(sys.argv[1]).read_bytes())
        draw.old.write(draw.file("opening.json"),dict(key=key.hex(),seal=revision,
                       design=draw.sha(draw.file("design.json").read_bytes())))
        print("opened after",revision)
    else:
        print("sealed",revision)
