"""Local-only generator for the already opened disjoint 171 archive."""
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'horizon'))
import directions
from directions import LAB,c
import joint

ID='neo-infinity-joint-172'
PRIOR='15f076d7902df2ba0b2f93f1df1b2fdc3a6d3d24a3855ad8692d5295cd3007ed'


def build():
    base=(LAB/'neo-infinity-joint-171.json').read_bytes()
    c.check(sha256(base).hexdigest()==PRIOR,'previous evidence')
    old=json.loads(base)
    c.check(sha256(Path(joint.__file__).read_bytes()).hexdigest()==old['controller'],'signed classifier')
    x,arms=directions.panels()
    _,metadata=c.scenes(bytes.fromhex(c.read('opening.json')['scene']))
    j=c.arrays('taps',c.read('live.json')['taps'])['terminal'].reshape(32,6,8,32)[:,:2].transpose(0,2,1,3)
    probes=np.random.default_rng(171016).integers(2,size=(32,6,64,2,16))*2-1
    rows=[]; labels=[]; scenes=[]; complete=[]; controls={k:[] for k in old['methods']}
    for s,meta in enumerate(metadata):
        ix=np.argsort(meta[4])[::2]
        for t,(i,k) in enumerate(combinations(ix,2)):
            ok=arms['residual'][1][s,[i,k]].all()
            def factors(xs):
                return np.stack([np.stack([joint.signed(xi,probes[s,t,:,z]) for xi in xs[s,m]],1)
                                 for z,m in enumerate([i,k])],axis=1)
            truth=factors(x)
            good=(truth.prod(-1)==-1).all(-1)
            for tag in controls:
                est=factors(arms[tag][0])
                if not ok and tag!='compact':
                    est*=0
                controls[tag].extend(est[good])
            for l in np.flatnonzero(good):
                labels.append(truth[l])
                scenes.append(s)
                complete.append(ok)
                if ok:
                    u,v=probes[s,t,l]*.25
                    rows.extend(np.concatenate((j[s,i,a],u,j[s,k,b],v)) for a in range(2) for b in range(2))
    mask=np.asarray(complete,bool)
    t=np.array(labels)
    answer=t[:,0,:,None]*t[:,1,None,:]
    c.check(mask.shape==(2718,) and mask.sum()==2527 and set(scenes)==set(range(32)) and
            joint.balanced(answer,np.broadcast_to(mask[:,None,None],answer.shape)),'eligibility')
    for name,grid in controls.items():
        grid=np.asarray(grid)
        matched=grid[:,0,:,None]*grid[:,1,None,:]==answer
        actual=[int(matched.sum()),int(matched.all((1,2)).sum()),int((grid==t).all((1,2)).sum())]
        c.check(actual==[old['methods'][name][key]['numerator'] for key in
                         ['cells','perfect_grid','factors']],'control '+name)
        controls[name]=grid
    perm=np.random.default_rng(172019).permutation(len(rows))
    wire=np.array(rows,dtype='<f8')[perm]
    c.check(wire.shape==(10108,96) and np.isfinite(wire).all(),'wire')
    return wire,perm,t,np.array(scenes),mask,controls


if __name__=='__main__':
    wire=build()[0].tobytes()
    if sys.argv[1:]==['emit']:
        sys.stdout.buffer.write(wire)
    else:
        print(sha256(wire).hexdigest(),len(wire))
