from importlib.machinery import SourceFileLoader
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np

SESSION="9ad8da91539f05fa109aeb3a7cdec75d2e7ad4e808f237339e49dd4c5f7ed20b"
src=Path("bin")/("v15-session-"+SESSION[:14])
if src.is_symlink() or hashlib.sha256(src.read_bytes()).hexdigest()!=SESSION:
    raise ValueError("session")
s=type(sys)("session")
SourceFileLoader("session",str(src)).exec_module(s)
c,w,f,br,nn=s.c,s.w,s.f,s.br,s.nn

witness=c.load("v15-witness","f66ec7c64db6b1f4b9c758b70af53d5e5e98c149c56c1b0c3d209391cfa231f5")


def main(role,controller,*hashes):
    p,rig,_,_=c.host(controller,"v15-replay",__file__)
    c.need(role=="replay" and len(hashes)==4,"role")
    start=time.monotonic()
    summaries={}
    for name,h in zip(["controls","sender","receiver","beta"],hashes,strict=True):
        rig.room()
        root=c.HOME/(s.ID+"-rx-store") if name=="receiver" else Path("runs")
        d,r=witness.replay(c.HOME/(s.ID+"-"+name),root,h)
        c.need(d["role"]==name and d["id"]==s.ID and d["guest"]==w.ELF,"role binding")
        if name=="controls":
            extra=dict(rejected=sum(not t["y"] for t in r))
            c.need(extra["rejected"]==2,"invalid controls")
        elif name=="sender":
            donor=d
            extra=dict(scales=witness.sender(d,r))
        elif name=="receiver":
            extra=dict(scales=witness.receiver(d,r,donor))
        else:
            extra=witness.beta(d,r)
        summaries[name]=dict(source=h,trace=d["trace"],programs=len(r),rows=d["rows"],**extra)
        print("replayed",name,len(r),d["rows"])
    s.finish(rig,s.claim(rig,role),role,start,controller=controller,verified=summaries,**p.accounting(rig))


if __name__=="__main__":
    main(*sys.argv[1:])
