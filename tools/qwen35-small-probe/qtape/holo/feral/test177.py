"""Offline fixtures only. No server, weights, SSH or VMs."""
import numpy as np
import judge177 as judge
from judge177 import s,f,e,oracle
from engine import check
import loans


def exercise():
    bank = s.calibration()
    rng = np.random.default_rng(701)
    keys = dict(image='11',world='22',noise='33',pads='44')
    x = s.image(keys['image'])
    a = []
    for i,cue in enumerate(x):
        j = rng.normal(size=(8,32))
        z = f.unit(cue.astype(float))*.7
        ix,_ = f.nearest(j,bank)
        rows = f.table_rows(bank,ix)
        sealed = []
        _,_,_,first,tables,callback = f.lease(cue,lambda v:rows,sealed.append)
        for table in tables:
            assert np.array_equal(callback(first),loans.KEYS[1:9])
            assert np.array_equal(callback(table[1:9,:16]),loans.KEYS[np.zeros(8,int)])
            callback(np.zeros_like(cue))
        assert np.array_equal(sealed,[rows])
        pred = f.predict(cue,j,z,z,bank,rows)
        a.append(dict(z=z,**pred))
    a = {k:np.stack([p[k] for p in a]) for k in a[0]}
    r = s.reports(keys,a['masks'])
    b = f.paid(a,a['masks'],r)
    for j,group in enumerate([['best'],f.ARMS]):
        cut = r.copy()
        cut[...,j,:] = -1
        alt = f.paid(a,a['masks'],cut)
        assert all(np.array_equal(b[k],alt[k]) for k in group)
    for sl in (slice(64),slice(64,None)):
        o = judge.panel(a,b,x,s.states(keys)[0],r,sl)
        assert o['expected']['best']<=o['expected']['raw']+1.e-12
        assert o['expected']['raw'] < o['expected']['j']  # Frozen calibration shrinks even correct signs.
        assert o['questions']==32768
    ix = np.zeros((100,64),int)
    assert oracle.compare(np.ones((64,1)),ix)['p']==2.**-64
    assert oracle.compare(np.zeros((64,1)),ix)['p']==1
    assert oracle.compare(-np.ones((64,1)),ix)['p']==1
    # Alter all future observations, preserving the prefix.
    j = f.unit(rng.normal(size=(8,32))*.01+1)
    v = f.unit(rng.normal(size=(8,16)))
    base = f.frame(v,j,.5)[0]
    assert not np.allclose(base,f.frame(v,j,.5,reverse=True)[0])
    assert np.array_equal(base[:4],f.frame(v[:4],j[:4],.5)[0])
    check(np.allclose(f.nearest(j,bank)[1],-f.nearest(-j,bank)[1]),'signed')
    for bad in [np.zeros((8,32)),np.full((8,32),np.nan)]:
        try:
            f.nearest(bad,bank)
        except ValueError:
            continue
        raise AssertionError('invalid direction accepted')
    print('PASS 128 synthetic scenes, 640 table epochs, cuts, ties, prefix, ledger and oracle')


if __name__=='__main__':
    exercise()
