"""Offline custody. Verify receipts and the Git prediction seal before opening."""
import io
import json
from pathlib import Path
import subprocess
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import draw as d
import encode as enc
import guest as g
import receiver as rx
import wire as w
from wire import check
from draw import sha

ROLES=("encode","commission","tape","mix","decode")
BANKS={"encode":["values","vectors"],"commission":["pilot"],"tape":["taps"],
       "mix":["wire","order"],"decode":["outputs"]}
RAW=[k+".json" for k in ROLES]+["design.json","owners.bin"]+[k+".npz" for names in BANKS.values() for k in names]
CODES="guest.py natural.c host.c draw.py encode.py test_leaf.py wire.py guest.json build16.py PLAN.md receiver.py custody.py verify.py score.py".split()
ROOT=d.LAB.parent
PREVIOUS="neo-q38-untagged-20261215-"


def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)


def seal(rev):
    check(len(rev)==40 and all(k in "0123456789abcdef" for k in rev),"revision")
    git("merge-base","--is-ancestor",rev,"HEAD")
    for p in [HERE/k for k in CODES]+[d.file(k) for k in RAW]:
        check(not p.is_symlink() and p.read_bytes()==git("show",rev+":"+str(p.relative_to(ROOT))),
              "changed since seal "+p.name)
    for tag in ("opening.json","results.json"):
        check(not git("ls-tree","-r","--name-only",rev,str(d.file(tag).relative_to(ROOT))),"late seal")
    check(sha(git("show","142370e:"+str((HERE/"guest.py").relative_to(ROOT))))==g.PILOT_CONTROLLER,
          "commission code")


def code(name):
    return sha((HERE/name).read_bytes())


def read(path):
    return json.loads(path.read_bytes())


def previous(tag):
    return json.loads(git("show","30c7dfe:lab/"+PREVIOUS+tag+".json"))


def verify():
    meta=read(d.file("design.json"))
    r={k:read(d.file(k+".json")) for k in ROLES}
    h={k:sha(d.file(k+".json").read_bytes()) for k in ROLES}
    er,p,t,m,y=[r[k] for k in ROLES]
    b=read(HERE/"guest.json")
    import build16
    check(d.NAME==enc.ID==meta["id"] and meta["n"]==d.N==enc.N==48 and meta["sampler"]==code("draw.py")
          and meta["streams"]["images"]==enc.X and meta["streams"]["layout"]==enc.LAYOUT,"design")
    check(b["build16.py"]==code("build16.py") and b["natural.c"]==code("natural.c") and
          b["standard.elf"]==g.BASE==build16.BASE and b["natural.elf"]==g.ELF
          and b["release"]==build16.RELEASE and g.WIRE==code("wire.py")
          and g.ENC==code("encode.py") and rx.GUEST==code("guest.py"),"runtime")
    for role,controller,boots in zip(ROLES,[g.ENC,g.PILOT_CONTROLLER,rx.GUEST,code("receiver.py"),code("receiver.py")],
                                     [0,13,37,0,0],strict=True):
        obj=r[role]
        info=obj["resources"]
        check(obj["id"]==d.NAME+"-"+role and obj["controller"]==controller,"role "+role)
        check(info["boots"]==boots and info["minimum_available"]>6<<30 and
              info["oom"]==info["swap"]==0 and 0<info["peak"]<info["high_bytes"]==6<<30 and
              info["max_bytes"]==8<<30 and all(int(info["memory_events"][j])==0
              for j in ("oom","oom_kill","max","high")),"resources "+role)
    pr=previous("encode")
    check(all(er[k]==pr[k] for k in ("worker","frame","calibration","projector","oracle","public"))
          and er["source"]==enc.X and er["archive"]["archive"]==pr["archive"]["archive"]
          and er["projector"]==enc.ROW and er["oracle"]==enc.REPLAY and er["errors"]["max"]<2.e-5 and
          er["io"]==[dict(cells=262144,mode="holo",reads=23464,sent=1537627008,steps=4616)]
          and er["masked"]==["relay/neo-janchors-20261215-fit.npz","bin/g-mpnet-78c0197b6159d9",
                             "bin/g-ilayout-"+enc.LAYOUT[:14]],"Qwen")
    check(t["encode"]==m["encode"]==h["encode"] and m["tape"]==h["tape"]
          and t["commission"]==h["commission"] and t["owners"]==sha(d.file("owners.bin").read_bytes())
          and t["layout"]==enc.LAYOUT and y["mix"]==h["mix"] and m["wire"]==y["wire"],"lineage")
    check(p["attached"]==t["attached"] and len(t["attached"])==2,"compatibility")
    for obj in (p,t):
        check(obj["module"]==g.ELF and obj["wirecode"]==g.WIRE and obj["release"]==g.BASE
              and obj["masked"]==g.masks(enc,obj is p),"V16 bindings")
    body,trace=g.chain()
    for k,image in enumerate([g.BASE,g.ELF]):
        q=t["attached"][k]
        a=q["chain"]
        check(q["image"]==image and a==t["attached"][0]["chain"] and a["opcode"]==60 and
              all(a[j]==v for j,v in trace.items()) and a["tape_restored_exact"] and
              a["sha_tape_before"]==a["sha_tape_after"]==sha(w.seed_bytes(164))
              and a["holo_json_sha256"]==sha(body),"OP60 compatibility")
    check(p["attached"][0]["registry"]!=p["attached"][1]["registry"],"registry")
    pr=previous("decode")
    check(all(y[k]==pr[k] for k in ("count","fit","package","arrays","reference","decoder"))
          and y["count"]==43952 and y["reverse"] and max(y["errors"].values())<1e-11
          and y["reference"]==rx.REF and y["rows"]==m["rows"]==rx.ROWS==36097
          and y["masked"]==rx.masks(enc,"decode") and m["masked"]==rx.masks(enc,"mix"),"frozen readout")
    bank={}
    for role,names in BANKS.items():
        for tag in names:
            raw=d.file(tag+".npz").read_bytes()
            check(sha(raw)==r[role][tag],"sealed "+tag)
            with np.load(io.BytesIO(raw),allow_pickle=False) as f:
                bank[tag]={k:f[k] for k in f.files}
            check(all(np.isfinite(x).all() for x in bank[tag].values()),"nonfinite "+tag)
    check(sha(bank["vectors"]["h"].tobytes())==er["hidden"] and
          sha(bank["values"]["j"].tobytes())==er["projected"],"messages")
    order=bank["order"]["order"]
    check(np.array_equal(np.sort(order),np.arange(rx.ROWS)),"blind permutation")
    check(bank["wire"]["j"].shape==(rx.ROWS,32),"receiver wire")
    for head in ("linear","residual"):
        pred=bank["outputs"][head]
        check(sha(pred.tobytes())==y["hashes"][head] and pred.shape==(rx.ROWS,16),"outputs")
    return meta,r,h,bank


def scenes(bank,layout):
    check(sha(layout)==enc.LAYOUT,"layout")
    perm=np.frombuffer(layout,"<u4")
    check(np.array_equal(np.sort(perm),np.arange(d.N*96)),"indices")
    a=bank["values"]["j"][perm].reshape(d.N,3,32,32)
    mixed=rx.arrange(a,bank["taps"])[bank["order"]["order"]]
    check(sha(mixed.tobytes())==sha(bank["wire"]["j"].tobytes()),"wire order")
    return a


if __name__=="__main__":
    rev=git("rev-parse","HEAD").decode().strip()
    seal(rev)
    meta,r,h,b=verify()
    if len(sys.argv)==3:
        scenes(b,Path(sys.argv[1]).read_bytes())
        key=Path(sys.argv[2]).read_bytes()
        check(sha(key)==meta["key"] and not d.file("opening.json").exists(),"opening")
        inputs,_=d.sample(key)
        check(d.design(key,inputs)==meta,"draw")
        d.store(d.file("opening.json"),dict(seal=rev,key=key.hex(),design=sha(d.file("design.json").read_bytes())))
        print("opened after",rev)
    else:
        print("sealed",rev,h["decode"])
