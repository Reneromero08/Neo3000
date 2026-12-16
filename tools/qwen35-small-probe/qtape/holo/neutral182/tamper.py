"""Failure injection in disposable Python objects only. Never touch receipts."""
from copy import deepcopy
from unittest.mock import patch
import unittest
import numpy as np
import audit182 as a
import blind182 as b
import pilot


class Alter(unittest.TestCase):
    def setUp(self):
        self.r=a.meta('pilot')
        self.deny=self.r['extras'][-1:]

    def test_lease_and_origin(self):
        for k in ('owner','header','hash','transaction','address','firmware','seal'):
            r=deepcopy(self.r)
            e=r['events'][0]
            bad='0'*64
            if k=='owner':
                e['owner']=bad
            if k=='header':
                e['receipt']['initrd_sha256']=bad
            if k=='hash':
                e['receipt']['sha_tape_after']=bad
            if k=='transaction':
                e['history'][1]['rx']=bad
            if k=='address':
                e['history'][0]['states'][1]=bad
            if k=='firmware':
                r['firmware']=bad
            if k=='seal':
                r['seals'][0]=bad
            with self.subTest(k=k),patch.object(a,'meta',return_value=r),self.assertRaises(ValueError):
                a.stage('pilot',pilot.smoke(),self.deny)

    def test_reseal(self):
        for k in ('Danswer','Dbridge','Bwrong','z','in'):
            r=deepcopy(self.r)
            data=a.data('pilot')
            data[k].flat[0]+=.5
            r['seals'][0]=a.loans.seal({k:t[0] for k,t in data.items()})
            with self.subTest(k=k),patch.object(a,'meta',return_value=r),patch.object(a,'data',return_value=data),self.assertRaises(ValueError):
                a.stage('pilot',pilot.smoke(),self.deny)

    def test_block_and_early_input(self):
        with self.assertRaises(ValueError):
            a.stage('pilot',pilot.smoke(),[])
        with self.assertRaisesRegex(ValueError,'premature design'):
            b.bind(a.meta('blind')['revision'],[])


if __name__=='__main__':
    unittest.main()
