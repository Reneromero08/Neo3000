"""Pre-blind training controller. Restricted to the pinned public split."""
import hashlib
import io
import json
from pathlib import Path
import sys
from types import ModuleType

import numpy as np

EMITTER = "ea10522ab62f2c8db12fdab716770197fdaec140c56d48710864e426d7de951e"
DECODER = "308b23f8f72c5b5afb229f2567cb61df5a2196d131979521418d059b24816ebd"
FIT = "neo-janchors-20261215-fit"


def boot():
    path = Path("bin")/("g-emitter-"+EMITTER[:14])
    raw = path.read_bytes()
    if path.is_symlink() or hashlib.sha256(raw).hexdigest()!=EMITTER:
        raise ValueError("emitter")
    emitter = ModuleType("emitter")
    emitter.__file__ = str(path)
    exec(compile(raw,str(path),"exec"),emitter.__dict__)
    api = emitter.runtime()
    return emitter,api,api.load("g-decoder",DECODER)


def read(e,path,h):
    raw = path.read_bytes()
    e.need(not path.is_symlink() and e.sha(raw)==h,"file integrity")
    return raw


def arrays(e,name,h):
    data = read(e,Path("relay")/(name+".npz"),h)
    with np.load(io.BytesIO(data),allow_pickle=False) as bank:
        return {k:bank[k] for k in bank.files}


def load_fit(e,seal):
    rec = json.loads(read(e,Path("relay")/(FIT+".json"),seal))
    e.need(rec["id"]==FIT and rec["emitter"]==EMITTER and rec["decoder"]==DECODER,"fit")
    p = arrays(e,FIT,rec["weights"])
    e.need(rec["arrays"]=={k:e.sha(v.tobytes()) for k,v in p.items()},"fit coordinates")
    return p,rec


def main(mode,seal,controller):
    e,api,d = boot()
    e.need(mode=="fit" and api.pin("g-train",controller).resolve()==Path(__file__).resolve(),"entry")
    rig = api.Rig()
    record = json.loads(read(e,Path("relay")/(e.ID+"-capture.json"),seal))
    e.need(record["controller"]==EMITTER and record["calibration"]==e.CAL and
           record["capture"]["worker"]==e.CUT and record["capture"]["references"]==576 and
           (record["train"],record["validation"])==(e.TRAIN,e.VALID),"capture")
    data = arrays(e,e.ID,record["data"])
    j,x = data["j"],data["x"]
    e.need(e.sha(j.tobytes())==record["wire"] and e.sha(x.tobytes())==record["source"]
           and np.array_equal(x,e.anchors()) and j.shape==(len(x),32),"split")
    s = api.load("g-study",e.STUDY)
    ref,meta = s.parameters(api,e.CAL)
    e.need(ref["direct"].shape==(33,16) and e.sha(ref["direct"].tobytes())==meta["arrays"]["direct"],
           "direct readout")
    attempt = api.Attempt(rig,FIT,controller)
    p,validation = d.fit(j,x,e.TRAIN,ref["direct"],rig.room)
    digest = e.store(rig,FIT,**p)
    check = arrays(e,FIT,digest)
    output = d.predict(j[e.TRAIN:],check)
    e.need(all(d.risk(x[e.TRAIN:],v)==validation["candidate" if k=="residual" else k]
               for k,v in output.items()),"reloaded scores")
    attempt.finish(runtime=e.RUNTIME,emitter=EMITTER,decoder=DECODER,capture=seal,
                   weights=digest,calibration=e.CAL,arrays={k:e.sha(v.tobytes()) for k,v in p.items()},
                   count=sum(v.size for v in p.values()),validation=validation,
                   outputs={k:e.sha(v.tobytes()) for k,v in output.items()})


if __name__=="__main__":
    main(*sys.argv[1:])
