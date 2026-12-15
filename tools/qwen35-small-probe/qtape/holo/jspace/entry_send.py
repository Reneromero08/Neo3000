"""Fresh 32-coordinate guest acquisition and independent raw-packet check."""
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
INPUT = "06bf3bb994e6c0ad5cd7887ae523a9bdf627e2aee7ce647950a11c1eac409f07"
SELECT = "4086385bc0a8c4b5c074b7b08192483d92c2835a3fe90cdde1056fd2e43220f7"
PACKET = "6f777158fb6ca526fbd22323d0f6d478c0e1e07ae14bc4db9e95a94c06e2fcdb"


def verify(rig,role,controller,source):
    pkt = c.load("j-packet",PACKET)
    base = c.load("relay-check",pkt.BASE)
    data = pr.record("entry-sender",source)
    c.need(data["controller"]==controller and len(data["boots"])==2*c.N,"run")
    ticket = c.claim(rig,role)
    start = time.monotonic()
    obs,sigs = [],[]
    for i,row in enumerate(data["boots"]):
        path = Path("runs")/("v12-"+row["packet"]+".holo")
        c.need(path.is_file() and not path.is_symlink() and row["disabled"]==(i>=c.N),"record")
        x,s = pkt.inspect(base,path.read_bytes(),row,data["off" if i>=c.N else "on"][i%c.N],data["bank"])
        obs.append(x)
        sigs.append(s)
    c.need(len(set(obs))==c.N and obs[:c.N]==obs[c.N:] and sigs[:c.N]==sigs[c.N:]
           and c.sha(b"".join(obs[:c.N]))==data["centered"],"pairs")
    return ticket,start,dict(controller=controller,source=source,checker=PACKET,programs=2*c.N,
                             live_products=c.N*32*1024,midpoints=len(obs),paired=c.N)


def main(role,controller,source=None):
    p,rig,_,_ = c.host(controller,"j-entry_send",__file__)
    if role=="entry-packet":
        ticket,start,out = verify(rig,role,controller,source)
        c.finish(rig,ticket,role,start,**out,**p.accounting(rig))
        return
    c.need(role=="entry-sender" and source is None,"sender")
    chosen = pr.record("select",SELECT)["selected"]
    k = c.LAYERS.index(chosen["donor"])
    _,y = pr.public()
    fa = f.Frame(y[:c.CAL,k],True)
    c.need(c.sha(fa.words.tobytes())==chosen["bank"],"projection")
    g = np.asarray(json.loads(c.pin("e-goals",INPUT).read_bytes()))
    c.need(g.shape==(c.N,16) and np.isfinite(g).all(),"distribution")
    rig.worker = str(c.pin("j-taps",c.TAP))
    start = time.monotonic()
    ticket = c.claim(rig,role)
    rig.open_archive()
    probe = pr.record("cal",pr.CAL)["capture"]["probes"]
    states,meta = c.extract(rig,g,probe,None)
    delta = (states[:,k].astype(float)-fa.center).astype("<f4")
    bank = fa.words[:32].tobytes()
    on,off = (np.stack([rig.measure(z,bank,disabled=flag) for z in delta]) for flag in [False,True])
    err = float(abs(on-fa.project(states[:,k])[:,:32]).max())
    c.need(err<1e-9 and not off.any(),"projection parity")
    c.finish(rig,ticket,role,start,controller=controller,goals=INPUT,selection=SELECT,capture=meta,
             bank=c.sha(bank),centered=c.digest(delta),parity_max=err,
             on=on.tolist(),off=off.tolist(),**rig.close())


if __name__=="__main__":
    main(*sys.argv[1:])
