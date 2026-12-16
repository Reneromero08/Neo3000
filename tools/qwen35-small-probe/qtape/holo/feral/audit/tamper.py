"""Negative controls on already saved material. Never contacts CatCAS."""
from pathlib import Path
import sys
from copy import deepcopy
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import steward as s
import reader as f
import loans
sys.path.insert(0,str(s.HERE.parent/'certified'))
import checkwire as cw


def verify():
    keys = s.read('opening.json')
    bank = s.read('design.json')['calibration']
    pad = np.random.default_rng(int(keys['pads'],16)).bytes(8192)
    x = s.image(keys['image'])
    a = s.arrays('first.npz')
    rec = s.read('first.json')
    def replay(ev):
        def job(i):
            vals = f.table_rows(bank,a['index'][i])
            return f.lease(x[i],lambda _:vals,lambda _:None)
        return cw.boot(ev,pad,17701,8,0,[job(i) for i in range(8)],None)
    good = rec['events'][0]
    replay(good)
    for path in [('owner',),('receipt','sha_tape_after'),('history',1,'tx'),
                 ('history',2,'rx'),('history',3,'states',2)]:
        bad = deepcopy(good)
        obj = bad
        for key in path[:-1]:
            obj = obj[key]
        obj[path[-1]] = '0'*64
        try:
            replay(bad)
        except (ValueError,AssertionError,RuntimeError):
            continue
        raise AssertionError(path)
    for name in ('first','paid'):
        rows = s.arrays(name+'.npz')
        for i,seal in enumerate(s.read(name+'.json')['seals']):
            d = {k:v[i].copy() for k,v in rows.items()}
            assert loans.seal(d)==seal
            d['full'].flat[0] = np.nextafter(d['full'].flat[0],0.5 if d['full'].flat[0]!=.5 else 1.)
            assert loans.seal(d)!=seal
    b = s.arrays('paid.npz')
    reports = s.reports(keys,a['masks'])
    for i,arms in enumerate([['best'],f.ARMS]):
        cut = reports.copy()
        cut[...,i,:] = -1
        out = f.paid(a,a['masks'],cut)
        assert all(np.array_equal(b[k],out[k]) for k in arms)
    print('Five wire corruptions and 256 single-ULP changes detected. Both cross-policy cuts passed.')


if __name__=='__main__':
    verify()
