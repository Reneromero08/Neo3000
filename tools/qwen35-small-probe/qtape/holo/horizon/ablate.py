"""Exploratory supplement to 169 on the same opened archive.

Ablate A or B with zeros, keeping the original joint availability fixed.
Also average over every donor with neither endpoint in common. Score a
missing donor as zero, then report differences on their exact intersection
to separate dropout. No oracle selection. This does not replace any null
from the blind test. Parent arithmetic and frozen vectors are unchanged.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from directions import LAB, panels, c, cones, bounds, vec, sub, reduce_row

REPORT=LAB/'neo-infinity-cones-169-ablate.json'
BASE='neo-infinity-cones-169.json'


def derive():
    x,methods=panels()
    _,labels=c.scenes(bytes.fromhex(c.read('opening.json')['scene']))
    cases=[]
    for name in ['residual','linear','matched']:
        for world in range(2):
            cases.append((name,str(world)))
    for name in ['residual','linear']:
        for donor in range(6):
            cases.append((name,'donor'+str(donor)))
    columns={}
    for name,arm in cases:
        a,ok=methods[name]
        rows=[]
        for s,label in enumerate(labels):
            order=label[4]
            c.check(np.array_equal(np.sort(order),np.arange(8)),'order')
            for i,k in enumerate(order):
                candidates=np.flatnonzero((order//2)!=(k//2))
                c.check(len(candidates)==6,'unrelated donors')
                y=sub(*map(vec,x[s,i]))
                if arm.startswith('donor'):
                    j=candidates[int(arm[-1])]
                    z=sub(*map(vec,a[s,j]))
                else:
                    j=i
                    z=[(1 if arm=='0' else -1)*t for t in vec(a[s,i,int(arm)])]
                rows.append(reduce_row(y,z,ok[s,j].all()))
        columns[name+'_'+arm]=rows
    # Every worker takes three consecutive columns in the declared order.
    flat=[v[0] for group in columns.values() for v in group]
    return columns,[flat[i:i+768] for i in range(0,len(flat),768)]


def evaluate(cols,blocks,receipt):
    import directions
    anchor=json.loads((LAB/BASE).read_bytes())
    c.check(receipt['packet']==cones.digest(blocks) and receipt['driver']==anchor['receipt']['driver']
            ==sha256(Path(cones.__file__).read_bytes()).hexdigest(),'pins')
    dist=[]
    for i,(worker,block) in enumerate(zip(receipt['workers'],blocks,strict=True)):
        z=cones.batch(block)
        c.check(worker['sha']==cones.digest(z) and worker['cpu']==i and worker['count']==768
                and worker['max_width']==max(b-a for a,b in z) and worker['sums']==list(map(sum,zip(*z))),
                'replay')
        dist.extend(z)
    groups={}
    for i,(k,rows) in enumerate(cols.items()):
        z=dist[256*i:256*(i+1)]
        a=np.array([(l+h)/(2*cones.Q) for l,h in z])
        c.check(np.max(abs(a-np.array([v[1] for v in rows])))<1.e-13,'chord')
        groups[k]=a
    ref=directions.records()
    rng=np.random.default_rng(169016)
    ix=rng.integers(32,size=(50000,32))
    def stats(values,valid=None):
        if valid is None:
            valid=np.ones_like(values,bool)
        count=valid.reshape(32,-1).sum(1)
        tot=(values*valid).reshape(32,-1).sum(1)
        return dict(n=int(count.sum()),mean=float(tot.sum()/count.sum()),
                    ci95=np.quantile(tot[ix].sum(1)/count[ix].sum(1),[.025,.975]).tolist())
    result={}
    for name in ('residual','linear','matched'):
        base=ref[name][:256]
        p=cones.batch([r[0] for r in base])
        c.check(bounds(p)==anchor['archive'][name]['mixed']['all'],'base')
        full=np.array([(l+h)/(2*cones.Q) for l,h in p])
        a,b=[groups[name+'_'+str(i)] for i in (0,1)]
        item=dict(a_only=stats(a),negative_b=stats(b),gain_over_a=stats(full-a),
                  gain_over_negative_b=stats(full-b),gain_over_better_per_pair=stats(full-np.maximum(a,b)))
        if name!='matched':
            arms=[name+'_donor'+str(i) for i in range(6)]
            other=np.stack([groups[k] for k in arms],axis=1)
            mask=np.array([[r[0] is not None for r in cols[k]] for k in arms]).T
            common=mask&np.array([r[0] is not None for r in base])[:,None]
            item.update(unrelated=stats(other),gain_over_unrelated=stats(full[:,None]-other),
                        common_only=stats(full[:,None]-other,common))
        result[name]=item
    return dict(receipt=receipt,source=sha256((LAB/BASE).read_bytes()).hexdigest(),
                controller=sha256(Path(__file__).read_bytes()).hexdigest(),results=result)


if __name__=='__main__':
    cols,blocks=derive()
    if sys.argv[1:2]==['emit']:
        with open(sys.argv[2],'xb') as f:
            f.write(cones.packed(blocks))
        print(cones.digest(blocks))
    else:
        if sys.argv[1:2]==['record']:
            lines=Path(sys.argv[2]).read_text().splitlines()
            [receipt]=[json.loads(l) for l in lines if l.startswith('{')]
            c.check(any('Deactivated successfully.' in l for l in lines),'status')
            d=evaluate(cols,blocks,receipt)
            d['service']=[l for l in lines if not l.startswith('{')]
            with REPORT.open('x') as f:
                json.dump(d,f,sort_keys=True,indent=2,allow_nan=False)
                f.write('\n')
        else:
            d=json.loads(REPORT.read_bytes())
            c.check(dict(evaluate(cols,blocks,d['receipt']),service=d['service'])==d,'result drift')
        print(d['results']['residual'])
