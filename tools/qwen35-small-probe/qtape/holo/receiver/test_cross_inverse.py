"""Exact dyadic certificates for recorded native and inverse-probe vectors."""
import json
import unittest

import numpy as np

import blind
import cross_blind as b
import cross_inverse as inv


def integers(values):
    # IEEE binary64 denominators are powers of two. One common positive
    # denominator gives an exact integer vector without a floating dot.
    pairs = [float(v).as_integer_ratio() for v in values]
    scale = max(y for _,y in pairs)
    return [x*(scale//y) for x,y in pairs]


def exact_dot(x,y):
    return sum(a*b for a,b in zip(x,y,strict=True))


def certificates():
    original = b.read("witness")["arms"]["direct"]
    vectors = b.read("inverse-vectors")["vectors"]
    keys = {k:bytes.fromhex(v) for k,v in b.read("opening")["keys"].items()}
    x,order = b.source(keys)
    lookup = {int(subject):i for i,subject in enumerate(order)}
    output = {}
    for i,label in enumerate(b.KEYS):
        q = blind.questions(b.derive(keys)[label],label).tolist()
        total = correct = certified = changes = 0
        for j,queries in enumerate(q):
            subject = 512*i+j
            row = lookup[subject]
            values = integers(original[row]+vectors[row])
            before,after = values[:16],values[16:]
            delta = [a-b for a,b in zip(before,after,strict=True)]
            square = exact_dot(delta,delta)
            target = integers(x[subject])
            for k,query in enumerate(queries):
                u = integers(query)
                native,new = exact_dot(before,u),exact_dot(after,u)
                truth = exact_dot(target,u)
                certified += int(native*native>square*exact_dot(u,u))
                changes += int(native*new<=0)
                correct += int(k<24 and truth*new>0)
                total += 1
        output[label] = dict(total=total,certified=certified,correct=correct,changes=changes)
    return output


class Inverse(unittest.TestCase):
    def test_inverse_without_fit(self):
        r = np.random.default_rng(6677)
        q,_ = np.linalg.qr(r.normal(size=(32,32)))
        x,mean,w = r.normal(size=(200,32)),r.normal(size=32),r.normal(size=(33,16))
        p = dict(gain=.125,emit=q*.125,mean=mean)
        message = x@p["emit"]+mean
        np.testing.assert_allclose(inv.invert(message,p,w),x@w[:32]+w[32],atol=1.e-12)
        p["emit"][0] *= 2.
        with self.assertRaises(ValueError):
            inv.invert(message,p,w)

    def test_exact_margin(self):
        results = certificates()
        reported = inv.audit()
        self.assertEqual(reported,b.read("inverse"))
        for k,d in results.items():
            self.assertEqual(d["total"],16384)
            self.assertEqual(d["changes"],0)
            self.assertEqual(d["certified"],d["total"])
            self.assertEqual(d["correct"],reported["panels"][k]["native"])
            self.assertEqual(d["correct"],reported["panels"][k]["correct"])

    def test_cancellation(self):
        # An ordinary binary64 evaluation in this order would give zero.
        vals = integers([2.**56,1.,-2.**56])
        self.assertEqual(exact_dot(vals,[1,1,1]),1)


if __name__=="__main__":
    unittest.main()
