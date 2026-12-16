"""Negative controls on opened evidence. Work only on in-memory mutations."""
import unittest
from copy import deepcopy
from unittest.mock import patch
import numpy as np
import wire183 as w
import study183 as b
import retrieval183 as r


class Evidence(unittest.TestCase):
    def test_matching(self):
        g=np.random.default_rng(123)
        a=g.normal(size=(512,32))
        self.assertEqual(r.match(a,a)['first'],256)
        self.assertEqual(r.match(a,np.roll(a,256,axis=0))['first'],0)
        with self.assertRaises(ValueError):
            r.examine({},np.zeros((33,16)))

    def test_gates(self):
        # Hold proposal witnesses fixed. No firmware or key changes.
        for role in ('blind','relay','ideal-relay'):
            args=b.inputs(role)
            original=b.meta(role)
            for kind in ('packet','status','owner','return','wire','origin','digest'):
                m=deepcopy(original)
                e=m['events'][0]
                if kind=='packet':
                    m['packet']='0'*64
                elif kind=='status':
                    m['resources']['memory_events']['high']='1'
                elif kind=='owner':
                    e['owner']='0'*64
                elif kind=='return':
                    e['receipt']['sha_tape_after']='0'*64
                elif kind=='wire':
                    e['history'][0]['rx']='0'*64
                elif kind=='origin':
                    m['controller']='0'*64
                else:
                    m['arrays_sha']='0'*64
                with self.subTest(role=role,kind=kind),patch.object(w,'meta',return_value=m):
                    with self.assertRaises(ValueError):
                        w.stage(role,*args)

    def test_reseal(self):
        for role in ('blind','relay','ideal-relay'):
            args=b.inputs(role)
            original=w.data(role)
            keys=('Acode','Dpred','Bpred') if role=='blind' else ('in','z','Dbridge','Baltered','Banswer','Dmutation')
            for key in keys:
                data=dict(original)
                data[key]=original[key].copy()
                data[key].flat[0]+=.5
                m=deepcopy(b.meta(role))
                m['seals'][0]=w.loans.seal({k:v[0] for k,v in data.items()})
                with self.subTest(role=role,key=key),patch.object(w,'meta',return_value=m),patch.object(w,'data',return_value=data):
                    with self.assertRaises(ValueError):
                        w.stage(role,*args)


if __name__=='__main__':
    unittest.main()
