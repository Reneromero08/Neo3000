"""Post-opening diagnostics, separate from the registered endpoints."""
import itertools
import sys
from copy import deepcopy
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
import study as s
import engine as e
import score
import loans
from engine import check


def custody():
    r = s.read('results.json')
    stages = [s.read('design.json')['code'],s.read('first.json')['revision'],
              s.read('paid.json')['revision'],r['seal']]
    groups = [s.DESIGN,s.FIRST,s.PAID,s.OPEN+['results.json']]
    previous = stages[0]
    for before,files in zip(stages,groups):
        hashes = set()
        for name in files:
            h, = s.git('log','--diff-filter=A','--format=%H','--',
                       str(s.path(name).relative_to(s.ROOT))).decode().split()
            hashes.add(h)
        h, = hashes
        check(s.git('rev-parse',h+'^').decode().strip()==before,'parent')
        s.git('merge-base','--is-ancestor',previous,before)
        s.bind(h,files,[])
        previous = h
    print('phase history and opening order verified')


def count(a,b):
    # Integrate out every hidden world and every erasure mask given the
    # observed camera bank. No empirical realized world or noise used.
    y = a['raw']
    total = np.zeros(3)
    for v,h in itertools.product((0,1),repeat=2):
        for left,right in itertools.product((0,1),repeat=2):
            weight = (.75 if left else .25)*(.75 if right else .25)/4
            observed = np.array([left,right],bool)
            for i,(name,j) in enumerate([('j',0),('raw',0),('raw',1)]):
                take = e.BITS[a['masks'][...,j]] & observed
                report = np.where(take,[h,h^v],-1)
                p,_ = score.reference(a[name],report)
                total[i] += weight*((p-y[:,:,h+2*v])**2).mean()
    gap = total[0]-total[2]
    check(abs(total[1]-total[2]-s.read('results.json')['raw_plan_regret'])<1e-12,'regret')
    print('integrated J, matched arithmetic, optimal arithmetic',total.tolist())
    print('planning share of expected gap',float((total[1]-total[2])/gap))

    keys = s.read('opening.json')
    reports = s.reports(keys,a['masks'])
    both = (reports[:,2,0]>=0).all(-1)
    for i in range(2):
        cut = reports[...,0,:].copy()
        cut[...,i] = -1
        p,_ = score.reference(y,cut)
        check((p[:,2,:48]==.5).all(),'single instrument informative')
    check(np.array_equal((b['certified'][:,2,:48]>=0).all(-1),both),'joint')
    print('vertical resolved',int(both.sum()),int(both.sum()*48))
    print('Q14 disagreements',int(np.count_nonzero(a['q14']!=y)))
    # Verify the exact axis, linear control and separation of purchased reports.
    cal = s.read('design.json')['calibration']
    check(np.array_equal(e.neural(a['z'][:,[7,0,1,2,3,4,5,6]],cal['j']),a['shuffled']),'shuffle')
    check(np.array_equal(e.neural(a['base'],cal['linear']),a['linear']),'linear')
    hyp = {k:a[k] for k in ('j','raw','linear','q14','shuffled')}
    for i in range(2):
        amended = reports.copy()
        amended[...,i,:] = -1
        other = e.finish(hyp,a['masks'],amended)
        names = ['best','best_certified'] if i==0 else ['j','raw','certified','shuffled','linear','q14']
        check(all(np.array_equal(other[k],b[k]) for k in names),'other reader leak')


def tamper(a):
    sys.path.insert(0,str(HERE.parent/'certified'))
    import checkwire as cw
    r = s.read('first.json')
    keys = s.read('opening.json')
    x = s.image(keys['image'])
    pads = np.random.default_rng(int(keys['pads'],16)).bytes(16*8192)
    def audit(event):
        jobs = [loans.job(u,lambda _:None) for u in x[:8]]
        cw.boot(event,pads[:8192],17601,8,0,jobs,None)
    event = r['events'][0]
    audit(event)
    for field in ['owner','tx','rx','states','sha_tape_after']:
        bad = deepcopy(event)
        if field=='owner':
            bad[field] = '0'*64
        elif field=='sha_tape_after':
            bad['receipt'][field] = '0'*64
        else:
            bad['history'][0][field] = ['0'*64] if field=='states' else '0'*64
        try:
            audit(bad)
        except ValueError as exc:
            check('full serial record' in str(exc),'unexpected rejection')
        else:
            raise ValueError('accepted changed '+field)
    # A small change should preserve the acquisition choice but break the seal.
    for i,h in enumerate(r['seals']):
        row = {k:v[i].copy() for k,v in a.items()}
        row['j'][0,:,0] = np.nextafter(row['j'][0,:,0],.5)
        check(np.array_equal(e.choose(row),row['masks']) and loans.seal(row)!=h,'changed forecast')
    print('5 altered guest records and 64 altered forecasts detected')


if __name__=='__main__':
    custody()
    a,b = s.arrays('first.npz'),s.arrays('paid.npz')
    count(a,b)
    tamper(a)
