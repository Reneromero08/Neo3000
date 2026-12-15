"""A has no questions. Every transmitted coefficient comes from the guest."""
from importlib.machinery import SourceFileLoader
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np

PROTOCOL = "0d92c18755f1aa7f4986cf854aece9c5c5ed38c5848a8412ef6fda114f95c631"
path = Path("bin")/("j-protocol-"+PROTOCOL[:14])
if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=PROTOCOL:
    raise ValueError("protocol")
pr = type(sys)("protocol")
SourceFileLoader("protocol",str(path)).exec_module(pr)
c,f,nn = pr.c,pr.f,pr.nn
GOALS = "5966a061fba6cd1f9084cc92bab0aea90e15f84d4f519d44a11b7822cddc96e2"


def main(role,controller,select):
    p,rig,_,_ = c.host(controller,"j-sender",__file__)
    cal = pr.record("cal",pr.CAL)
    chosen = pr.record("select",select)["selected"]
    k = c.LAYERS.index(chosen["donor"])
    x,y = pr.public()
    fa = f.Frame(y[:c.CAL,k],True)
    c.need(c.sha(fa.words.tobytes())==chosen["bank"],"projection drift")
    g = np.asarray(json.loads(c.pin("j-goals",GOALS).read_bytes()))
    c.need(g.shape==(c.N,16) and np.isfinite(g).all(),"sensor input")
    banks = [fa.words[i:i+32].tobytes() for i in range(0,256,32)]
    rig.worker = str(c.pin("j-taps",c.TAP))
    if role=="check":
        print("bank verified",chosen["donor"],rig.minimum)
        return
    c.need(role=="sender","role")
    start = time.monotonic()
    ticket = c.claim(rig,role)
    rig.open_archive()
    states,metadata = c.extract(rig,g,cal["capture"]["probes"],None)
    delta = (states[:,k].astype(float)-fa.center).astype("<f4")
    c.need(len(np.unique(delta,axis=0))==c.N,"subjects")
    outputs = []
    for j,bank in enumerate(banks+[banks[0]]):
        values = np.stack([rig.measure(z,bank,disabled=(j==8)) for z in delta])
        outputs.append(values)
        print("program batches",j+1,"elapsed",round(time.monotonic()-start))
    on,off = np.column_stack(outputs[:8]),outputs[-1]
    reference = fa.project(states[:,k])
    err = float(np.max(abs(on-reference)))
    c.need(err<1e-9 and (off==0).all(),"projection verification")
    c.finish(rig,ticket,role,start,controller=controller,selection=select,goals=GOALS,
             capture=metadata,centered=c.digest(delta),banks=list(map(c.sha,banks)),
             parity_max=err,on=on.tolist(),off=off.tolist(),**rig.close())


if __name__=="__main__":
    main(*sys.argv[1:])
