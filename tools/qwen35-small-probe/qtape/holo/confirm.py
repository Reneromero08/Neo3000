"""Final disjoint holdout. Use the exact frozen paired encoder functions."""
import hashlib
from importlib.machinery import SourceFileLoader
import json
import os
from pathlib import Path
import sys
import time

import numpy as np

STUDY = "neo-relay-confirm-20261215"
COMMIT = "99c7e255f92d7b294c856d146e014504e2c7f3b047e434a3b628cde2a1210422"
INPUT = "5839b104600cf8df1b461c244fd62f0e562e0306a8dd599b35b79f38ddd17a2e"
ENCODERS = "57e896ca6f7817e2ce5ae0f9f8eb3f7f143306f2a780bb21db0df4eaf5942a1e"
SPLIT = (512,768,261)


def load(prefix,sha):
    f = Path("bin")/(prefix+"-"+sha[:14])
    if f.is_symlink() or hashlib.sha256(f.read_bytes()).hexdigest() != sha:
        raise ValueError("dependency")
    module = type(sys)(prefix)
    SourceFileLoader(prefix,str(f)).exec_module(module)
    return module


def execute(role,digest,controller):
    if os.uname().nodename != "catcas" or os.geteuid()!=1000 or os.getuid()!=1000:
        raise ValueError("dedicated inference user only")
    cf = load("relay-recover",ENCODERS)
    p = load("relay-images",cf.PREVIOUS)
    i,c = p.load("isolate"),p.load("image_channel")
    c.SPLIT = SPLIT
    n,_,m = SPLIT
    c.check(i.verified("relay-confirm",controller).resolve()==Path(__file__).resolve(), "controller")
    _,e,forward = i.modules()
    g = sys.modules["geometry"]
    api = forward.tape_api()
    rig = api["Rig"]()
    rig.worker = api["pinned"]("holo-latent",e.STRICT)
    mini = p.load("minilm")
    path = i.verified("mini-six",mini.CHECKPOINT)
    if role == "check":
        print("verified",STUDY,rig.minimum)
        return
    c.check(role in ("sender","receiver"),"role")
    result = Path("relay")/(STUDY+"-"+role+".json")
    c.check(not result.exists() and not result.is_symlink(),"consumed")
    claim = (STUDY+" "+role).encode()
    start = time.monotonic()
    if role == "sender":
        c.check(digest==INPUT,"input")
        raw = i.verified("confirm-goals",INPUT).read_bytes()
        x = np.frombuffer(raw,dtype=np.uint8).reshape(n+m,64)
        rig.open_archive()
        stats = []
        rig.svc["durable_write"](result,claim)
        with forward.worker(rig,"holo",stats) as run:
            answer = cf.send(c,g,x,run,rig,api)
        c.check(len(rig.log)==2*m and stats[0]["observations"]==n+m,"budget")
        answer.update(workers=stats,**rig.close())
    else:
        for blocked in ("runs","models","bin/confirm-goals-"+INPUT[:14],"relay/"+STUDY+"-sender.json"):
            c.check(not os.access(blocked,os.R_OK),"visibility")
        wire = json.loads(i.verified("confirm-receive",digest).read_bytes())
        rig.svc["durable_write"](result,claim)
        weights = mini.weights(path)
        ref = mini.conformance(weights)
        counts = []

        def run(x):
            rig.room()
            counts.append(len(x))
            return mini.encode(weights,x)

        answer = cf.receive(c,g,wire,run)
        c.check(counts == [1280]+([768]+[m]*10)*2,"receiver budget")
        answer.update(observations=counts,reference_error=ref,encoder=mini.CHECKPOINT,
                      **p.accounting(rig))
    answer.update(study=STUDY,role=role,inputs=digest,controller=controller,encoders=ENCODERS,
                  commitment=COMMIT,seconds=time.monotonic()-start)
    raw = json.dumps(answer,allow_nan=False,separators=(",",":")).encode()+b"\n"
    print("sealed",result,rig.svc["publish"](result,raw,claim))


if __name__=="__main__":
    execute(*sys.argv[1:])
