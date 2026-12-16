"""Second proof using exact rational elimination, plus corruption controls."""
from fractions import Fraction as Q
import json
import sys
import unittest

import numpy as np
import neo_secant_verify as v
from neo_secant import nearest, predict, MOD, SCALE, WIDTH

RAW = (v.LAB/'neo-secant-v1.bin').read_bytes()
REPORT = json.loads((v.LAB/'neo-secant-v1.json').read_bytes())


def inverse_norm(d):
    n = len(d)
    a = [row + [Q(i == j) for j in range(n)] for i,row in enumerate(d)]
    for j in range(n):
        pivot = next(i for i in range(j,n) if a[i][j])
        a[pivot], a[j] = a[j], a[pivot]
        a[j] = [x/a[j][j] for x in a[j]]
        for i in range(n):
            if i != j:
                a[i] = [x-a[i][j]*y for x,y in zip(a[i],a[j])]
    assert all(row[:n] == [Q(i == j) for j in range(n)] for i,row in enumerate(a))
    return max(sum(abs(x) for x in row[n:]) for row in a)


def verify_minor(rows, cols):
    # Independent conversion via Python's exact float ratios and nextafter.
    assert len(cols) == len(rows)-1
    y = rows[:,cols]
    diff = [[Q(float(x))-Q(float(y0)) for x,y0 in zip(r,y[0])] for r in y[1:]]
    norm = inverse_norm(diff)
    spacing = np.nextafter(abs(y),np.float32(np.inf))-abs(y)
    err = max(sum(Q(float(x))+Q(float(y0)) for x,y0 in zip(r,spacing[0]))
              for r in spacing[1:])
    assert norm*err < 1
    return dict(cols=cols, rank=len(cols), norm_product=float(norm*err),
                max_absolute_error_floor=float(1/(2*len(cols)*norm)))


def proof():
    _, h, _, _, y = v.parse(RAW)
    return [dict(full=verify_minor(np.concatenate((a,b)),c['columns']),
                 interior=verify_minor(b,v.obstruction(b)['columns']))
            for a,b,c in zip(h,y,REPORT['certificates'])]


class Checks(unittest.TestCase):
    def test_exact_rank(self):
        self.assertEqual(v.digest(RAW), '87a5765a137cbb48aacccb3863ed28335426c54f594122f1ff281bdb929b93a6')
        _, h, _, _, y = v.parse(RAW)
        saved = json.loads((v.LAB/'neo-secant-v1-minors.json').read_bytes())
        self.assertEqual(len(saved), v.N)
        for i,pair in enumerate(saved):
            self.assertEqual(pair['full'], verify_minor(np.concatenate((h[i],y[i])),pair['full']['cols']))
            self.assertEqual(pair['interior'],verify_minor(y[i],pair['interior']['cols']))
            self.assertEqual(pair['full']['rank'],17)
            self.assertEqual(pair['interior']['rank'],15)

    def test_replay(self):
        out = v.audit(RAW)
        # Selection of a numerical pivot is not part of the observation.
        self.assertEqual([c['rank'] for c in out.pop('certificates')],[17]*4)
        for k,r in out.items():
            if k in ('disabled','primary','wrong','nearest'):
                for key,val in r.items():
                    self.assertAlmostEqual(val,REPORT[k][key],places=10)
            else:
                self.assertEqual(r,REPORT[k])
        self.assertEqual(out['ordinary_changes'],0)
        self.assertEqual(out['primary']['exact_rows'],0)
        self.assertEqual(out['restored_groups'],192)

    def test_quantization(self):
        for bits in (0, 1, (1<<23)-1, 1<<23, 0x3f800000, 0x7f7fffff, 0xbf800000):
            value = np.uint32(bits).view('<f4')
            self.assertEqual(nearest(v.word(value)*SCALE),bits)
        self.assertEqual(nearest(SCALE//2), 0)
        self.assertEqual(nearest(3*SCALE//2), 2)
        self.assertEqual(nearest((1<<165)+(1<<141)),0x3f800000)
        self.assertEqual(nearest((1<<165)+(3<<141)),0x3f800002)

    def test_independent_rounding_and_owner(self):
        _, h, t, y, _ = v.parse(RAW)
        for i,(a,b) in enumerate(h):
            for j,k in enumerate(t[i]):
                k = int(k)
                cell = [MOD-1]
                for mute,other in [(True,b),(False,h[(i+1)%4,1]),(False,b)]:
                    predict(a, other, k, cell, mute)
                    self.assertEqual(cell, [MOD-1])
                # Check all words by adjacent FP32 midpoints, without using nearest().
                q = y[i,j]
                lo = np.nextafter(q,np.float32(-np.inf))
                hi = np.nextafter(q,np.float32(np.inf))
                for x,z,l,mid,r in zip(a,b,lo,q,hi):
                    raw = (SCALE-k)*v.word(x) + k*v.word(z)
                    low = (v.word(l)+v.word(mid))*(SCALE//2)
                    high = (v.word(mid)+v.word(r))*(SCALE//2)
                    self.assertTrue(low <= raw <= high)
                    if raw in (low,high):
                        self.assertEqual(int(mid.view('u4'))%2,0)

    def test_corruption(self):
        for i in (1, 8*4096+3, 8*4096+33, 8*4096+64):
            data = bytearray(RAW)
            data[i] ^= 1
            with self.assertRaises(ValueError):
                v.parse(bytes(data))
        with self.assertRaises(ValueError):
            v.parse(RAW[:-5])

    def test_known_dependence(self):
        x = np.arange(18,dtype='f4')[:,None]*np.ones((1,WIDTH),dtype='f4')
        self.assertIsNone(v.obstruction(x))


if __name__ == '__main__':
    if sys.argv[1:] == ['--proof']:
        print(json.dumps(proof(),indent=2,allow_nan=False))
    else:
        unittest.main()
