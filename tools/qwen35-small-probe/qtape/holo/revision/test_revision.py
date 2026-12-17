"""Offline evidence, shortcut and mutation tests. Never load the model."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import audit as a


class Public(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record=json.loads((a.LAB/'op190-native.json').read_bytes())
        cls.contract=a.git(a.PUBLIC,'lab/mission.json')
        cls.panel=list(a.P.panel(19002,4))

    def test_selection(self):
        self.assertEqual(a.qualify(self.record,self.contract),'isolated')
        self.assertEqual(a.P.sha(bytes.fromhex(a.frozen()[1])),
                         a.P.sha(bytes.fromhex(self.record['public']['isolated']['heads'])))

    def test_task_shortcuts(self):
        c=self.record['public']['isolated']['counts']
        self.assertEqual((c['prior_only'],c['late_only'],c['three_bits'],c['arithmetic']),
                         (24,24,32,32))
        self.assertEqual(a.shortcuts(self.panel)['perfect'],1024)
        for key in (lambda p,t:p, lambda p,t:t, lambda p,t:(p>0,t>0)):
            groups={}
            for _,(p,t) in self.panel:
                row=groups.setdefault(key(p,t),[0,0])
                row[int(p+t>0)]+=1
            self.assertEqual(sum(max(v) for v in groups.values()),24)

    def test_public_mutations(self):
        for key,value in [('pick','supervised'),('eligible',False),('late',''),
                          ('consumed',''),('final','ff'*4096),('scores',[0,0]),('choices',[1,1])]:
            r=deepcopy(self.record)
            group=r['public']['isolated']
            target=r if key=='pick' else group if key=='eligible' else group['live'][0]
            target[key]=value
            with self.subTest(key=key), self.assertRaises(ValueError):
                a.qualify(r,self.contract)

    def test_no_borrowed_authority(self):
        r=deepcopy(self.record)
        g=r['public']['isolated']
        g['erased']=g['live']
        with self.assertRaises(ValueError):
            a.qualify(r,self.contract)
        with self.assertRaises(ValueError):
            a.qualify(self.record,self.contract+b' ')


class Blind(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs=a.load()

    def test_evidence(self):
        counts=a.verify(*self.inputs)
        self.assertEqual(len(counts['guest_seconds']),11)
        self.assertEqual(counts['native']['live']['arithmetic'],64)
        self.assertEqual(counts['guest']['three_bits'],8)

    def test_seal_and_binding(self):
        c,h,s,r=self.inputs
        for changed in [(c+b' ',h,s,r),(c,h,b'x'*32,r),(c,'ff'*8200,s,r),
                        (c,h,s,{k:v for k,v in r.items() if k!='10'})]:
            with self.assertRaises(ValueError):
                a.verify(*changed)

    def test_receipt_mutations(self):
        for key,field,index in [('0','trace',0),('1','trace',49),('2','scores',1),
                                ('3','choices',0),('4','consumed',None),('5','receipt','after'),
                                ('6','header',0),('7','wire_sha',None),('8','header',5),
                                ('9','final',None),('10','header',2)]:
            c,h,s,r=deepcopy(self.inputs)
            vm=r[key]['vm']
            if index is None:
                vm[field]=''
            elif field=='scores':
                vm[field][index]=float('nan')
            elif field=='choices':
                vm[field][index]^=1
            elif field=='header' and index==5:
                vm[field][index]=vm[field][4]
            else:
                vm[field][index]='0'*64
            with self.subTest(arm=key),self.assertRaises(ValueError):
                a.verify(c,h,s,r)

    def test_control_swap(self):
        c,h,s,r=deepcopy(self.inputs)
        cpu=r['cpu']
        cpu['live'],cpu['erased']=cpu['erased'],cpu['live']
        with self.assertRaises(ValueError):
            a.verify(c,h,s,r)


if __name__=='__main__':
    unittest.main()
