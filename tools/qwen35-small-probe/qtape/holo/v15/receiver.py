"""Receiver role. Only live guest emissions can supply the primary two-position inputs."""
from concurrent.futures import ThreadPoolExecutor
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
MAPS=["141305f943dc593fa96cc3bee0078239136ab4d2301669b3bd744aa1456edf19",
      "4a207bcd7ba704918a36639770b9ccece552b1ebca11c9636ceb4ad533667a4e",
      "d74f5b3419ec07bda6652ee6952fdfc0040c239d1cf15f793b2fffbccb2e85a7"]


def isolated():
    for name in ("models","bin/v15-source-0c9b914a0ed2c5",
                 *[c.HOME/(s.ID+"-sender."+ext) for ext in ["json","trace"]]):
        try:
            with Path(name).open("rb") as stream:
                stream.read(1)
        except PermissionError:
            continue
        raise ValueError("sender accessible")
    c.need(Path("runs").samefile(c.HOME/(s.ID+"-rx-store")),"packet isolation")


def factors(view,targets,rotation):
    # Evaluate the affine fit on the zero and coordinate basis. The intercept
    # and the J→recipient rotation are inside the operator on tape.
    probes=np.vstack((np.zeros((1,32)),np.eye(32)))
    values=br.ridge(view,targets,probes@rotation)
    affine=np.vstack((values[1:]-values[0],values[0]))
    a,d,b=np.linalg.svd(affine,full_matrices=False)
    return a[:,:16]*d[:16],b[:16],dict(spectrum=d.tolist(),
        relative_tail=float(np.linalg.norm(d[16:])/np.linalg.norm(d)),
        full_max=float(abs((a*d)@b-affine).max()),affine=c.digest(affine))


def readout(cam,q,arrays,rig):
    proto,mean=cam.prototypes()
    direction=proto[q.ravel()]
    queries=cam.sensor(1.5*np.eye(16)[q.ravel()])

    def one(item):
        label,obj=item
        rig.room()
        z=np.stack((np.repeat(obj.astype("f"),2,0),queries),axis=1)
        y=nn.blocks(cam.w,nn.embed(cam.w,z))[:,1].astype(float)-mean[q.ravel()]
        def score(t):
            return (t*direction).sum(1).reshape(-1,2)
        crossed=y.reshape(-1,2,384)[:,::-1].reshape(-1,384)
        return label,score(y),score(crossed),c.digest(z[:,0])

    scores,hashes={},{}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for label,same,cross,h in pool.map(one,arrays.items()):
            hashes[label]=h
            scores[label]=same
            if label=="live":
                scores["cross"]=cross
    return scores,hashes


def main(role,controller,wire,query):
    p,rig,_,_=c.host(controller,"v15-receiver",__file__)
    isolated()
    c.need(role=="receiver","role")
    start=time.monotonic()
    link=w.Link(c,rig)
    x,cams,views,maps,_,_=s.calibration(p,rig)
    c.need([c.digest(r) for r in maps]==MAPS,"changed alignment")
    ticket=s.claim(rig,role)
    channel=np.frombuffer(c.pin("v15-wire",wire).read_bytes(),"<f8").reshape(128,64)
    q=np.asarray(json.loads(c.pin("v15-query",query).read_bytes()))
    live,off=channel[:,:32],channel[:,32:]
    c.need(np.isfinite(channel).all() and not off.any() and q.shape==(128,2) and q.min()>=0
           and q.max()<8 and (q[:,0]!=q[:,1]).all(),"packet")
    shift=br.next_subject(f,live)
    scores,details,common={}, {}, {}
    for j,name in enumerate("BC",1):
        common[name]=c.digest(live)
        rot=maps[j].T
        view=views[j]
        cam=cams[name]
        targets=cam.sensor(x).astype(float)
        a,b,meta=factors(view,targets,rot)
        arrays={}
        for label,v in [("live",live),("shift",shift),("disabled",off)]:
            # Each arm traverses independently, including the intercept-only control.
            arrays[label]=s.batches(link,np.column_stack((v,np.ones(len(v)))),a,b)
        repeated=s.batches(link,np.column_stack((live,np.ones(len(live)))),a,b,0xDEADBEEF)
        c.need(np.array_equal(repeated,arrays["live"]),"seed-sensitive reconstruction")
        dense=br.ridge(view,targets,live@rot)
        diag=s.errors(arrays["live"],dense)
        diag["by_coordinate_max"]=abs(arrays["live"]-dense).max(0).tolist()
        arrays["dense"]=dense
        print("reconstructed",name,diag["max"],diag["relative"],flush=True)
        results,used=readout(cam,q,arrays,rig)
        results["linear"]=np.take_along_axis(br.ridge(view,x,live@rot),q,1)
        scores[name]=results
        details[name]=dict(fit=meta,emitted=c.digest(repeated),consumed=used,
                           error=diag,margin_error=s.errors(results["live"],results["dense"]),
                           model=cam.sha)
    donor=np.take_along_axis(br.ridge(views[0],x,live@maps[0].T),q,axis=1)
    votes=np.stack((donor,scores["B"]["live"],scores["C"]["live"]),axis=2)
    c.need(np.array_equal(np.sign(votes),np.sign(votes.astype("f"))),"margin collapse")
    accepted=link.vote(votes)
    c.need(np.array_equal(accepted,link.vote(votes,seed=0xDEADBEEF)),"OP58 seed")
    for mode in ("dup","stale","invalid"):
        c.need(not link.vote(votes,mode).any(),"veto "+mode)
    faulty=votes.copy()
    faulty[:,:,2]*=-1
    false_vote=link.vote(faulty)
    c.need(not false_vote[accepted!=0].any(),"wrong sign accepted")
    wrong=np.stack((donor,scores["B"]["shift"],scores["C"]["shift"]),axis=2)
    result=dict(donor=donor.tolist(),decision=accepted.tolist(),fault=false_vote.tolist(),
                wrong=link.vote(wrong).tolist())
    result["arms"]={k:{name:v.tolist() for name,v in bucket.items()} for k,bucket in scores.items()}
    s.finish(rig,ticket,role,start,controller=controller,query=query,wire=wire,common=common,
             details=details,maps=MAPS,**result,**link.seal(rig,s.ID,role),**p.accounting(rig))


if __name__=="__main__":
    main(*sys.argv[1:])
