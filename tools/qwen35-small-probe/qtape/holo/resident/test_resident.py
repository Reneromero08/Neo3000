"""Model-free tests using a deliberately trivial memory with no Qwen dependency."""
import unittest
import json
import audit
import numpy as np
import resident as r


class Replica:
    def __init__(self):
        self.rows = []
    def __call__(self, i, x):
        self.rows = self.rows[:i]+[x]
        return self.rows[0 if i==1 else i]


class Contract(unittest.TestCase):
    def test_recorded_controls(self):
        data = json.loads((audit.LAB/'neo-resident-187-pilot.json').read_bytes())
        scores = audit.score(data)
        self.assertEqual(scores['errors'],[11])
        self.assertTrue(scores['passed'])
        self.assertEqual(scores['posthoc_correct_phase_signs'],2048)
        self.assertEqual(scores['posthoc_scalar_triples'],64)
        data['arms']['erase'][0]['response']['first_port'] ^= 1
        with self.assertRaisesRegex(ValueError, 'translation'):
            audit.score(data)

    def test_mismatched_prefix_and_owner(self):
        raw = (audit.LAB/'neo-resident-187-pilot.json').read_bytes()
        data = json.loads(raw)
        data['arms']['negate'][5]['hidden'][1] = '0'*64
        with self.assertRaisesRegex(ValueError,'prefix'):
            audit.score(data)
        data = json.loads(raw)
        data['boots'][0]['owner'] = '0'*64
        with self.assertRaisesRegex(ValueError,'packet or mask'):
            audit.score(data)

    def test_capacity(self):
        self.assertEqual(audit.capacity(), [48,56,60,64])

    def test_commission_receipt_and_tampering(self):
        data = json.loads((audit.LAB/'neo-resident-187-commission.json').read_bytes())
        audit.commission(data)
        data['boots'][0]['events'][0][1] = '0'*64
        with self.assertRaisesRegex(ValueError,'wire hashes'):
            audit.commission(data)

    def test_misreported_return(self):
        data = json.loads((audit.LAB/'neo-resident-187-commission.json').read_bytes())
        data['boots'][1]['receipt']['after'] = '0'*64
        with self.assertRaisesRegex(ValueError,'boot closure'):
            audit.commission(data)

    def test_full_cross_and_simple_impostor(self):
        step = Replica()
        heads = r.calibrate(step)
        cases = r.panel(18711)
        self.assertEqual(len({(r.gate(c[0]),r.gate(c[1]),*p) for c,p,_ in cases}),64)
        for c,p,_ in cases:
            a,b,y = r.simple(c,p)
            def arms(k):
                out = r.infer(step,heads,c,p,None,k)['response']
                return [out['first_port'],out['next_port'],int(out['polarity']>0)]
            self.assertEqual(arms('plain'),[a,b,y])
            self.assertEqual(arms('negate'),[a,1-b,r.gate(p[3-b])])
            self.assertEqual(arms('late'),arms('negate'))
    def test_gate(self):
        for x in (np.nan,np.inf,-np.inf,0.,-0.):
            with self.assertRaises(ValueError):
                r.gate(x)
    def test_owner(self):
        self.assertNotEqual(r.digest(r.owner(3)),r.digest(r.owner(4)))
        with self.assertRaisesRegex(ValueError,'boot seal'):
            r.Wire(None,lambda n: bytes(n),bytes(152),17,bytes(32))
        w = object.__new__(r.Wire)
        w.seal = bytes(32)
        w.read = lambda n: b'Z'+b'x'*32
        with self.assertRaisesRegex(ValueError,'owner return'):
            w.closed()


if __name__ == '__main__':
    unittest.main()
