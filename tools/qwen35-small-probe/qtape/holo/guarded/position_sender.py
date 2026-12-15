"""Pre-panel position conformance and explicit-coordinate singletons on CatCAS."""
import hashlib
import json
from pathlib import Path
import sys
from types import ModuleType

import numpy as np

RUNTIME = "4f9a34547ba56966eb80b1649f5a653d4ec4409b66aed37ba7e6d263843961fb"
STUDY = "6ef319a4fd7a527a88343dab0bd7fe5660c7628dbf1e1bcc400fbdc517d8b158"
TAPS = "c1aaed504c34a27d8d86febe0c8b3cd30ca636448476a939294f54f0897ba007"
PRIOR = "0471bf596342388f99883d9178b193427e1063ff8dbecea9a61a3850ef2bfae6"
HIDDEN = "80bbbc29756118bca50bb5654cecba166fde9da24cc1eac67592c4420489d6bd"
SIZE = 576*5*1024


def proof(r,controller):
    return (r["controller"]==controller and r["runtime"]==RUNTIME and r["study"]==STUDY and
            r["prior"]==PRIOR and r["capture"]["hidden"]==HIDDEN and
            r["capture"]["taps"]==TAPS and r["capture"]["historical"] and
            r["words"]==SIZE and r["differences"]==0 and
            r["resources"]["boots"]==r["resources"]["oom"]==r["resources"]["swap"]==0)


def main(role,*argv):
    *args,controller = argv
    f=Path("bin")/("g-runtime-"+RUNTIME[:14])
    raw=f.read_bytes()
    if f.is_symlink() or hashlib.sha256(raw).hexdigest()!=RUNTIME:
        raise ValueError("runtime")
    api=ModuleType("runtime")
    exec(compile(raw,str(f),"exec"),api.__dict__)
    api.need(api.pin("g-position_sender",controller).resolve()==Path(__file__).resolve(),"origin")
    study=api.load("g-study",STUDY)
    rig=api.Rig()
    s=rig.session
    api.need(s.pr.CAL==PRIOR, "historical study")
    c=s.c
    c.TAP=TAPS
    rig.worker=str(c.pin("j-taps",TAPS))
    name=study.ID+"-positions"
    if role=="positions":
        api.need(not args,"unexpected input")
        x,reference=s.pr.public()
        api.need(x.shape==(576,16) and reference.shape==(576,5,1024)
                 and c.digest(reference)==HIDDEN, "public inputs")
        attempt=api.Attempt(rig,name,controller)
        rig.open_archive()
        probes=s.pr.record("cal",PRIOR)["capture"]["probes"]
        observed,meta=c.extract(rig,x,probes,None)
        bad=observed.view("<u4")!=reference.view("<u4")
        attempt.finish(study=STUDY,runtime=RUNTIME,prior=PRIOR,inputs=c.digest(x),
                       capture=meta,words=bad.size,differences=int(bad.sum()),
                       by_layer=bad.sum((0,2)).tolist(),archive=rig.close_archive())
        return
    api.need(role in ("shift-sender","replica-sender") and len(args)==3,"role")
    calibration,verified,source=args
    path=Path("relay")/(name+".json")
    raw=path.read_bytes()
    api.need(not path.is_symlink() and api.sha(raw)==verified and proof(json.loads(raw),controller),
             "explicit positions")
    params,metadata=study.parameters(api,calibration)
    api.need(metadata["controller"]==STUDY and metadata["guest"]==api.MIXED,"frame")
    attempt=api.Attempt(rig,study.ID+"-"+role,controller)
    attempt.record.update(study=STUDY,positions=verified)
    study.sender(api,rig,attempt,params,calibration,source)


if __name__=="__main__":
    main(*sys.argv[1:])
