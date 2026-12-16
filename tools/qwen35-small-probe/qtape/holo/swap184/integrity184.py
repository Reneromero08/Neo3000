"""Fail-closed and assignment checks on published Study 184 captures."""
from copy import deepcopy
from unittest.mock import patch
import unittest
import numpy as np
import study184 as b
from heads184 import file,meta,check,heads,sha,MODELS,OPS
from transport184 import audit


class Integrity(unittest.TestCase):
    def test_swap(self):
        # Equality of physical inputs. Check law pairings independently of score labels.
        original=b.payload('relay')
        cross=b.payload('swap-relay')
        self.assertEqual(original['j'].tobytes(),cross['j'].tobytes())
        self.assertEqual(original['decoder'].tobytes(),cross['decoder'].tobytes())
        self.assertEqual(original['private'][:,::-1].tobytes(),cross['private'].tobytes())
        self.assertNotEqual(original['private'].tobytes(),cross['private'].tobytes())
        for k,first,second in zip('DB','SR','RS'):
            for p,name in [(original,first),(cross,second)]:
                self.assertEqual(sha(p[k+'w'].tobytes()),meta('fit')['hashes'][k+name+'native'])
            self.assertNotEqual(original[k+'w'].tobytes(),cross[k+'w'].tobytes())
        p,deny=b.bound('swap-relay')
        for key in ('private','Dw','Bw','pads'):
            wrong=dict(p)
            wrong[key]=original[key]
            with self.subTest(key=key),self.assertRaises(ValueError):
                audit.stage('swap-relay',wrong,deny)
        with self.assertRaises(ValueError):
            audit.stage('swap-relay',p,[])

    def test_return(self):
        for role in b.ROLES:
            args=b.bound(role)
            original=meta(role)
            for key in ('receipt','owner','message','mask','source','digest','pressure'):
                r=deepcopy(original)
                e=r['events'][0]
                if key=='receipt':
                    e['receipt']['sha_tape_after']='0'*64
                elif key=='owner':
                    e['owner']='0'*64
                elif key=='message':
                    e['history'][0]['rx']='0'*64
                elif key=='mask':
                    r['extras'][-1]='0'*64
                elif key=='source':
                    r['controller']='0'*64
                elif key=='pressure':
                    r['resources']['memory_events']['high']='1'
                else:
                    r['arrays_sha']='0'*64
                with self.subTest(role=role,key=key),patch.object(audit,'meta',return_value=r):
                    with self.assertRaises(ValueError):
                        audit.stage(role,*args)

    def test_resealed(self):
        for role in b.ROLES:
            args=b.bound(role)
            raw=audit.data(role)
            keys=['Acode','Bpred','Dpred'] if role=='blind' else [
                'in','z','Dbridge','Bbridge','Daltered','Baltered','Danswer','Banswer','Dmutation','Bmutation']
            for key in keys:
                r=deepcopy(meta(role))
                a=dict(raw)
                a[key]=raw[key].copy()
                a[key].flat[0]+=.5
                r['seals'][0]=audit.loans.seal({k:v[0] for k,v in a.items()})
                with self.subTest(role=role,key=key),patch.object(audit,'meta',return_value=r),patch.object(audit,'data',return_value=a):
                    with self.assertRaises(ValueError):
                        audit.stage(role,*args)

    def test_binary64(self):
        p=meta('precision')
        paths=[b.HERE/'precision184.py',b.H/'neutral182/station.py',b.H/'neutral182/reference182.py']
        for k,f in zip(('controller','prior','kernel'),paths):
            self.assertEqual(p[k],sha(f.read_bytes()))
        self.assertEqual(p['blocked'],meta('design')['blind'])
        self.assertEqual(p['receipts'],[sha(file(t+'.json').read_bytes()) for t in b.ROLES[1:]])
        self.assertEqual(sum(t['count'] for t in p['stats'].values()),4096)
        self.assertTrue(all(0<=t['rms']<=t['maximum']<1.e-4 for t in p['stats'].values()))
        self.assertFalse(any(map(int,p['resources']['memory_events'].values())))
        self.assertEqual(p['resources']['swap'],0)


if __name__=='__main__':
    unittest.main()
