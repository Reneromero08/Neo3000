"""Complementary checks on opened receipts, transfer mutations and lane independence."""
from copy import deepcopy
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import custody179 as s
from custody179 import c,loans
sys.path.insert(0,str(s.HERE.parent/'certified'))
import checkwire as cw


def guard():
    seeds = s.load('opening.json')
    raw = np.random.default_rng(int(seeds['pads'],16)).bytes(16384)[8192:]
    j = s.arrays('encode')['J']
    a = s.arrays('read')
    b = s.arrays('fit')
    r = s.load('read.json')
    def verify(ev):
        jobs = [c.lease(part,lambda _:None) for row in j[:8] for part in c.split(row)]
        return cw.boot(ev,raw,17901,16,0,jobs,None)
    good = r['events'][0]
    verify(good)
    for loc in [('owner',),('history',3,'states',1),('history',12,'tx'),
                ('history',9,'rx'),('receipt','sha_tape_after')]:
        bad = deepcopy(good)
        v = bad
        for key in loc[:-1]:
            v = v[key]
        v[loc[-1]] = '0'*64
        try:
            verify(bad)
        except ValueError as exc:
            assert 'full serial record' in str(exc)
        else:
            raise AssertionError(loc)
    for i,h in enumerate(r['seals']):
        d = {k:v[i].copy() for k,v in a.items()}
        assert loans.seal(d)==h
        for n,k in enumerate(c.ALL):
            p = d['prob'][n,0,0]
            d['prob'][n,0,0] = np.nextafter(p,0. if p else 1.)
            assert loans.seal(d)!=h,k
            d['prob'][n,0,0] = p
        q = j[i].copy()
        z = d['z'].copy()
        q[1:] = -q[1:]
        z[1:] = -z[1:]
        _,forecasts = c.read(q,z,b)
        assert np.array_equal(forecasts[:,0],d['prob'][:,0])
    print('PASS five wire corruptions, 1408 altered forecasts, 128 lane independence checks')


if __name__=='__main__':
    guard()
