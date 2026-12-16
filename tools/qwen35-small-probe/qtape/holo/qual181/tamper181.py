"""All corruption stays in memory. Never modify the saved evidence."""
from copy import deepcopy
from unittest.mock import patch
import unittest
import audit181 as a
import blind181 as b
import numpy as np


class Tamper(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.buf,cls.deny,_=a.p.prepare(32)
        cls.record=a.meta('recheck')

    def test_events(self):
        for field in ('owner','before','state','tx','rx','firmware','swap','denied'):
            r=deepcopy(self.record)
            ev=r['events'][0]
            if field=='owner':
                ev['owner']='0'*64
            elif field=='before':
                ev['receipt']['sha_tape_before']='0'*64
            elif field=='state':
                ev['history'][0]['states'][1]='0'*64
            elif field in ('tx','rx'):
                ev['history'][0][field]='0'*64
            elif field=='swap':
                r['resources']['swap']=1
            elif field=='denied':
                r['denied']=[]
            else:
                r['firmware']='0'*64
            with self.subTest(field=field),patch.object(a,'meta',
                    side_effect=lambda role,original=a.meta:r if role=='recheck' else original(role)):
                with self.assertRaises(ValueError):
                    a.check_stage('recheck',self.buf,self.deny)

    def test_input(self):
        raw=bytearray(self.buf)
        raw[50]^=1
        with self.assertRaisesRegex(ValueError,'packet'):
            a.check_stage('recheck',raw,self.deny)

    def test_ambiguity(self):
        with self.assertRaisesRegex(ValueError,'ambiguous'):
            b.score181.route({},np.zeros((8,2,16)),np.zeros(8),np.zeros((8,2,16)))

    def test_keys(self):
        with self.assertRaisesRegex(ValueError,'early design'):
            b.bind(a.meta('encode')['revision'],[],b.DRAW)


if __name__=='__main__':
    unittest.main()
