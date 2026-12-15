"""Verify freeze ancestry and continuous inputs before opening and replaying all scores."""
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

import panel as p
import scoring
import custody
import entry_local

c=p.c
ROOT=p.LAB.parent
REG="6d963eb7e971cd40d1277e5e540e0eb3a9e8ddfc"
LOCK="b146e4c966d48d9da2936cc160a3932db32f13f5"
SEAL="dfe143121846a6f8e0f49976fd21cb00c257c871"


def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)


def pinned(rev,file):
    rel=file.relative_to(ROOT).as_posix()
    raw=git("show",rev+":"+rel)
    c.need(not file.is_symlink() and raw==file.read_bytes(),rel)
    return c.sha(raw)


def load_receipts():
    for x,y in [(REG,LOCK),(LOCK,SEAL),(SEAL,"HEAD")]:
        git("merge-base","--is-ancestor",x,y)
    for rev,names in [(REG,"PLAN.md build_guest.py guest.json panel.py vector.c wire.py session.py controls.py sender.py"),
                      (LOCK,"receiver.py scoring.py")]:
        for name in names.split():
            pinned(rev,p.HERE/name)
    for role in ["sender","receiver","opening","report"]:
        rel=str(p.path(role).relative_to(ROOT))
        c.need(not git("ls-tree",LOCK if role in ("sender","receiver") else SEAL,"--",rel),"premature record")
    manifest=json.loads((p.HERE/"guest.json").read_bytes())
    records,hashes={},{}
    for role in ["controls","sender","receiver"]:
        hashes[role]=pinned(REG if role=="controls" else SEAL,p.path(role))
        a=records[role]=json.loads(p.path(role).read_bytes())
        c.need(a["id"]==p.ID and a["role"]==role and a["guest"]==manifest["guest"]
               and a["registry"]==records["controls"]["registry"] and not (a["swap"] or a["oom"])
               and a["minimum_available"]>6*2**30 and a["programs"]==sum(a["opcounts"].values())
               and a["controller"]==c.sha((p.HERE/(role+".py")).read_bytes()),"receipt "+role)
    return records,hashes


def validate(key,a,r):
    g,q,order=p.panel(key)
    old=[]
    for tag,derive in [("",custody.generate),("-entry",entry_local.sample)]:
        z=json.loads((p.LAB/(c.ID+tag+"-opening.json")).read_bytes())
        old.extend(derive(bytes.fromhex(z["key"]))[:2])
    population=np.vstack([g,c.training(),*old])
    c.need(len(np.unique(population,axis=0))==len(population),"repeated subjects")
    live=np.asarray(a["shared"],"<f8")
    shared=c.digest(live[order])
    c.need(a["source"]==c.sha(p.pack(g.tolist())) and r["query"]==c.sha(p.pack(q.tolist()))
           and r["wire"]==c.sha(p.wire(a,order)) and r["common"]==dict.fromkeys("BC",shared)
           and a["repeat"]==c.digest(live) and len(np.unique(live,axis=0))==128
           and a["error"]["max"]<2e-5 and a["maps"]==r["maps"]
           and a["capture"]["final"]==c.REF,"custody")
    truth=np.sign(np.take_along_axis(g[order],q,1))
    return scoring.score(r,truth,q,scoring.raw_baseline(g[order],q)),len(population)


def main(directory=None):
    records,hashes=load_receipts()
    key=((Path(directory)/"key").read_bytes() if directory else
         bytes.fromhex(json.loads(p.path("opening").read_bytes())["key"]))
    score,n=validate(key,records["sender"],records["receiver"])
    opening=dict(id=p.ID,key=key.hex(),reg=REG,lock=LOCK,seal=SEAL,records=hashes,unique=n)
    for name,v in [("opening",opening),("report",score)]:
        data=p.pack(v)
        if directory:
            with p.path(name).open("xb") as out:
                out.write(data)
        c.need(data==p.path(name).read_bytes(),name)
    print("reproduced",score["gates"],"unique",n)


if __name__=="__main__":
    main(*sys.argv[1:])
