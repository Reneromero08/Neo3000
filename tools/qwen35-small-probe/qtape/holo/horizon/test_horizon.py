import random
import sys
from fractions import Fraction as F
from pathlib import Path
import unittest

import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import cones
import directions
import late


class Check(unittest.TestCase):
    def test_symmetric(self):
        cones.selfcheck()
        for n in (1,2,10,200,1024):
            a=1<<n
            for c in [1,a-1,a-2,a]:
                p=cones.probability([c,a,a])
                q=cones.probability([-c,a,a])
                self.assertEqual(p,(cones.Q-q[1],cones.Q-q[0]))

    def test_chord(self):
        randomizer=random.Random(169)
        for _ in range(256):
            a,b=([F(randomizer.randint(-1000,1000)) for _ in range(16)] for _ in range(2))
            r,p,_=directions.reduce_row(a,b,True)
            l,h=cones.probability(r)
            self.assertLess(abs((l+h)/(2*cones.Q)-p),1.e-14)
        with self.assertRaises(ValueError):
            cones.probability([5,1,2])

    def test_pack(self):
        for s in range(-8,9):
            a=[(-1)**i*(late.Q-1) for i in range(16)]
            a[int(s>0)]+=s
            b=[-v for v in a]
            z=late.pack(a,b)
            self.assertEqual(len(z),50)
            self.assertEqual(late.unpack(z),[2*v for v in a])
        with self.assertRaises(ValueError):
            late.unpack(bytes([255])*50)
        with self.assertRaises(ValueError):
            late.pack([1]*16,[0]*16)

    def test_donor_symmetry(self):
        x,m=directions.panels()
        c=directions.c
        _,labels=c.scenes(bytes.fromhex(c.read('opening.json')['scene']))
        n=0
        for s,meta in enumerate(labels):
            order=meta[4]
            partner=np.argsort(order)[order^1]
            self.assertTrue(np.array_equal(x[s,partner],x[s,:,::-1]))
            n+=int((np.roll(order,-1)==(order^1)).sum())
            self.assertTrue(all(np.count_nonzero(order//2!=i//2)==6 for i in order))
        self.assertEqual(n,38)
        for k in ['linear','residual']:
            self.assertEqual(int(m[k][1].all(2).sum()),248)
        self.assertEqual(248/256/2,.484375)


if __name__=='__main__':
    unittest.main()
