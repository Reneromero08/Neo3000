"""Public in-process transport fixtures. No keys, model weights, disk packets or QEMU."""
import copy
import hashlib
import json
from pathlib import Path
import struct
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np

import j_witness as audit
import panels
import runtime
import score_study
import study

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v15"))
try:
    import wire
    import witness
finally:
    sys.path.pop(0)


def batches(link,x,a,b,seed=17,off=False):
    return np.vstack([link.multiply(x[i:i+8],a,b,seed,off) for i in range(0,len(x),8)])


class Fixture(wire.Link):
    """Exercise the real Python wire against simulated guest replies."""
    def __init__(self):
        self.rig=self
        self.history=[]
        self.store={}

    def boot(self,op,data,seed):
        frame=struct.pack("<8s4I32s2I",b"HOLO140\0",1,op+100,0,len(data),
                          hashlib.sha256(data).digest(),seed,0)+data
        h=audit.sha(frame)
        self.store[h]=frame
        initial=wire.marked(seed)
        rows=[]
        _,_,size,n,r,m,off,_=struct.unpack_from("<8I",data)
        if op==57:
            v=np.frombuffer(data,"<i4",offset=32)
            a=v[:n*r].reshape(r,n)
            b=v[n*r:(n+m)*r].reshape(m,r)
            for i,inp in enumerate(v[(n+m)*r:].reshape(size,n)):
                x=np.zeros_like(inp) if off else inp
                z,sa=wire.collapse(x,a)
                y,sb=wire.collapse(z,b)
                rows.append(dict(index=i,closed=initial,input=wire.marked(seed,x),
                    latent=wire.marked(seed,x,z),output=wire.marked(seed,x,z,y),
                    a=sa,b=sb,vector=y.tobytes().hex()))
        else:
            assert op==55
            for i,(base,draft) in enumerate(np.frombuffer(data,"<u4",offset=32).reshape(size,2,n)):
                # The only registered mutations here flip the last bit.
                flip=int(not np.array_equal(base,draft))
                prefix=wire.marked(seed,base)
                rows.append(dict(index=i,closed=initial,prefix=prefix,recovered=prefix,
                    selected=prefix,draft=wire.marked(seed,draft),ulp=flip,flinch=flip,
                    vector=base.tobytes().hex()))
        return (dict(opcode=op,initrd_sha256=h,tape_restored_exact=True,sha_tape_before=initial,
                     sha_tape_after=initial,rows=rows,accepted=True),),h

    def evidence(self):
        self.trace=json.dumps(self.history).encode()
        return dict(packets=[t["packet"] for t in self.history],trace=audit.sha(self.trace),
            programs=len(self.history),rows=sum(len(t["receipt"]["rows"]) for t in self.history),
            opcounts={str(o):sum(t["receipt"]["opcode"]==o for t in self.history) for o in (55,57,58)})


class Public(unittest.TestCase):
    def test_dependency_identity(self):
        self.assertEqual(audit.sha(Path(study.__file__).read_bytes()),audit.STUDY)
        self.assertEqual(audit.sha(Path(runtime.__file__).read_bytes()),audit.RUNTIME)
        self.assertEqual(audit.sha(Path(witness.__file__).read_bytes()),audit.WITNESS)
        self.assertEqual(panels.ID,audit.ID)

    def test_public_verification(self):
        locks={k:audit.sha(k.encode()) for k in audit.ROLES}
        hashes={tag:audit.sha(tag.encode()) for tag in ("live","late","severed","null","rotate","dense")}
        records,verified={},{}
        for role in audit.ROLES[1:]:
            sender=role.endswith("-sender")
            tape=dict(programs=48 if sender else 240, rows=384 if sender else 2304)
            records[role]=dict(tape=tape,details={k:dict(received=hashes) for k in audit.WIDTH})
            verified[role]=dict(**tape,packet_bytes=1,trace_bytes=2)
            if sender:
                verified[role]["scales"]=[-26]*16
            else:
                verified[role]["verified"]={k:dict(inputs=hashes,words=128*w,clean=128,repaired=128)
                                             for k,w in audit.WIDTH.items()}
        d=dict(id=audit.ID+"-witness",controller="stub",locks=locks,study=audit.STUDY,
               runtime=audit.RUNTIME,guest=runtime.MIXED,witness=audit.WITNESS,verified=verified,
               resources=dict(boots=0,oom=0,swap=0,high_bytes=runtime.HIGH,max_bytes=runtime.LIMIT,
                              minimum_available=13<<30,peak=32<<20))
        def check(receipt):
            return score_study.verify_transport(receipt,"stub",locks,records)
        self.assertEqual(check(d)["rows"],5376)
        for modified in (dict(d,locks={}),dict(d,verified={}),dict(d,study="stale"),
                         dict(d,resources=dict(d["resources"],boots=1))):
            with self.assertRaises(ValueError):
                check(modified)
        bad=copy.deepcopy(d)
        bad["verified"]["replica-receiver"]["verified"]["D"]["inputs"]["live"]="drift"
        with self.assertRaisesRegex(ValueError,"witness input hashes"):
            check(bad)

    def test_transport(self):
        # Deliberately include different per-batch exponent ranges.
        rng=np.random.default_rng(51517)
        x=rng.normal(0,.05,(128,1024)).astype("<f4")
        x[8:16]*=8
        params=dict(basis=rng.normal(0,.05,(1024,32)),emit=rng.normal(0,.125,(32,32)))
        sender=Fixture()
        def project(seed,off=False):
            return batches(sender,x,params["basis"],params["emit"],seed,off)
        shared=project(17)
        original=dict(shared=shared.tolist(),repeat=wire.digest(project(0xdeadbeef)),
                      null=wire.digest(project(17,True)),tape=sender.evidence())
        rows,count=audit.history(witness,original,sender.store.__getitem__,sender.trace,lambda:None)
        self.assertEqual((count["programs"],count["rows"]),(48,384))
        scales=audit.origin(witness,original,rows,params)
        self.assertGreater(len(set(scales)),1)
        rows[1],rows[0]=rows[0],rows[1]
        with self.assertRaises(ValueError):
            audit.origin(witness,original,rows,params)
        # A digest-correct logical address still fails the required physical route.
        entry=sender.history[0]
        raw=sender.store[entry["packet"]]
        bad=raw[:12]+struct.pack("<I",57)+raw[16:]
        h=audit.sha(bad)
        with self.assertRaisesRegex(ValueError,"physical envelope"):
            audit.inspect(witness,bad,dict(entry,packet=h,receipt=dict(entry["receipt"],initrd_sha256=h)))
        with self.assertRaises(ValueError):
            audit.inspect(witness,raw,dict(entry,receipt=dict(entry["receipt"],sha_tape_after="0"*64)))
        with self.assertRaises(ValueError):
            audit.history(witness,original,sender.store.__getitem__,sender.trace+b" ",lambda:None)
        self.recipients(rng,params,shared)

    def recipients(self,rng,params,shared):
        link=Fixture()
        _,order,q=panels.draw(bytes(32),"shift")
        payload=shared[order].tobytes()
        queries=q.tobytes()
        files={audit.sha(data):SimpleNamespace(read_bytes=lambda data=data:data)
               for data in (payload,queries)}
        params["direct"]=rng.normal(size=(33,16))
        calibration={"checks":{}}
        for label,width in audit.WIDTH.items():
            a=rng.normal(size=(33,16))
            b=rng.normal(size=(16,width))
            params.update({label+"a":a,label+"b":b,label+"dense":a@b,label+"w":np.ones(16)})
            calibration["checks"][label]=dict(model=label,readout=wire.digest(params[label+"w"]))
        def rotation(d):
            u,r=np.linalg.qr(np.random.default_rng(58116).normal(size=(d,d)))
            return u*np.sign(r.diagonal())
        class Readout:
            # A public arithmetic stub, with only the query available on the cut arm.
            def __init__(self,api,rig,name):
                self.sha=name
                self.depth=12 if name=="D" else 6
            def features(self,data,probes,cut):
                return probes if cut==self.depth else probes*data[:,:16]
        rig=SimpleNamespace(register=lambda:None,link=lambda:link,session=SimpleNamespace(
            c=SimpleNamespace(digest=wire.digest),batches=batches,
            f=SimpleNamespace(orthogonal_random=rotation),errors=lambda a,b:None))
        api=SimpleNamespace(need=runtime.need,pin=lambda name,h:files[h])
        attempt=Mock()
        with patch.object(study,"trace",lambda *args:link.evidence()), \
             patch.object(study,"isolation"),patch.object(study,"Camera",Readout),patch("builtins.print"):
            study.receiver(api,rig,attempt,params,calibration,"dummy",audit.sha(payload),audit.sha(queries))
        data=attempt.finish.call_args.kwargs
        rows,stats=audit.history(witness,data,link.store.__getitem__,link.trace,lambda:None)
        self.assertEqual((stats["programs"],stats["rows"]),(240,2304))
        def run(records=rows,receipt=data):
            return audit.receiver(witness,receipt,records,params,payload,queries)
        result=run()
        self.assertEqual(set(result),set("BCD"))
        self.assertEqual(result["D"]["words"],128*768)
        for i,j in ((0,1),(16,0),(32,40),(40,41),(48,64),(64,48),(80,0),(239,238)):
            altered=rows.copy()
            altered[i]=rows[j]
            with self.assertRaises(ValueError):
                run(altered)
        for key in ("live","late","severed","dense","rotate","null"):
            altered=copy.deepcopy(data)
            altered["details"]["D"]["received"][key]="0"*64
            with self.assertRaisesRegex(ValueError,"receiver consumption"):
                run(receipt=altered)
        altered=copy.deepcopy(data)
        altered["donor"][42][0]+=1
        with self.assertRaisesRegex(ValueError,"donor control"):
            run(receipt=altered)
