"""Offline controls for joint dependence, bit encoding, custody and routing."""
import unittest
from fractions import Fraction as Q

import numpy as np
from neo_joint import SIZE, cw06, forecast, design, digest
from neo_joint_verify import DIR, audit, contrast
import json

RAW = (DIR/'neo-joint-v1.bin').read_bytes()
REC = json.loads((DIR/'neo-joint-v1.json').read_bytes())


def scalar(bits):
    # In common exact units of 2^-149. Do not use float conversion.
    exp = (bits >> 23) & 255
    if exp == 255:
        raise ValueError('nonfinite')
    gap = 1 << max(0,exp-1)
    mantissa = ((bits&0x7fffff) | ((1<<23) if exp else 0))
    return (-1 if bits>>31 else 1)*gap*mantissa, gap


class Joint(unittest.TestCase):
    def test_replay(self):
        self.assertEqual(digest(RAW),'0e954aafe5b2dcda177a3d59c8b0916cf9698dddef6722fdcc6a894717902d09')
        self.assertEqual(audit(RAW), REC)

    def test_product_design(self):
        x, _ = design(RAW[:32])
        for scene in x:
            for j in range(16):
                for i in range(4):
                    change = abs(scene[j] - scene[j^(1<<i)])
                    self.assertTrue(np.array_equal(change, (np.arange(1024)//256==i)/256))

    def test_complete_table(self):
        # One bit per address simultaneously checks every basis function.
        for d in range(16):
            for h in range(16):
                reads = []
                def access(i):
                    reads.append(i)
                    return 1<<i
                self.assertEqual(cw06(access,h,d),1<<h)
                self.assertIn(h,reads)

    def test_nonlinear_controls(self):
        # Arbitrary cubic interaction versus a full four-way interaction.
        for mask in range(16):
            tbl = {i:int((i&mask)==mask) for i in range(16)}
            for d in range(16):
                for h in range(16):
                    supplied = {i:v for i,v in tbl.items() if i!=h}
                    self.assertEqual(forecast(supplied,h,d),tbl[h]^(mask==15))
            y = np.array(list(tbl.values()),dtype='<f4')[:,None]
            self.assertEqual(contrast(y)['separated'],int(mask==15))
        with self.assertRaises(ValueError):
            forecast(tbl,3,1)

    def test_independent_interaction(self):
        # Independently sum/contrast by an integer butterfly. Also prove
        # the uniform bound attainable by removing the signed contrast.
        target = np.frombuffer(RAW[64+60*SIZE:64+64*SIZE],'<u4').reshape(4,1024)
        prior = np.frombuffer(RAW[32:32+60*SIZE],'<u4').reshape(4,15,1024)
        for i,s in enumerate(REC['scenes']):
            cube = list(prior[i])
            cube.insert(s['held'],target[i])
            self.assertEqual(len(set(a.tobytes() for a in cube)),16)
            worst = 0
            for col in zip(*cube):
                rows = [scalar(int(b)) for b in col]
                a = [n for n,g in rows]
                original = a.copy()
                for _ in range(4):
                    a = [x-y for x,y in zip(a[::2],a[1::2])]
                total = a[0]
                gap = sum(g for n,g in rows)
                self.assertGreater(abs(total),gap)
                worst = max(worst,abs(total)-gap)
                approx = [16*n-(-1)**j.bit_count()*total for j,n in enumerate(original)]
                self.assertEqual(sum((-1)**j.bit_count()*z for j,z in enumerate(approx)),0)
            self.assertEqual(float(Q(worst,1<<153)),s['real']['absolute_floor'])

    def test_damaged(self):
        for pos in (33,32+60*SIZE,64+60*SIZE):
            bad = bytearray(RAW)
            bad[pos] ^= 1
            with self.assertRaises(ValueError):
                audit(bytes(bad))
        with self.assertRaises(ValueError):
            audit(RAW[:-1])


if __name__ == '__main__':
    unittest.main()
