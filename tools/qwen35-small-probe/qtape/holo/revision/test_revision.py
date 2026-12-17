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
        self.assertEqual(counts['single_coordinate']['perfect'],1024)
        self.assertEqual(counts['matched'],dict(strength=16,reply=16))
        self.assertEqual(counts['replayed'],['2','3','8'])
        self.assertFalse(counts['original_complete'])
        self.assertTrue(counts['guest_pass'])
        self.assertFalse(counts['guest_erasure_flip'])

    def test_preregistered_failure(self):
        counts=a.verify(*self.inputs)
        live,wrong,erased=(counts['native'][k] for k in ('live','wrong','erased'))
        self.assertEqual((live['correct'],wrong['correct'],erased['correct']),(64,48,41))
        self.assertEqual((live['switch'],wrong['switch'],erased['switch']),(16,6,0))
        self.assertEqual(live['switch']-wrong['switch'],10)
        self.assertFalse(counts['native_pass'])
        self.assertEqual(counts['decision'],'failed')

    def test_forced_port_cannot_see_reply(self):
        group=self.inputs[-1]['cpu']
        for j in range(0,64,2):
            x,y=group['wrong'][j:j+2]
            for key in ('late','choices','scores','trace','final'):
                self.assertEqual(x[key],y[key])
            self.assertNotEqual(group['live'][j]['late'],group['live'][j+1]['late'])

    def test_wrong_correction_contract(self):
        c,h,s,r=deepcopy(self.inputs)
        r['2']['contract']=a.P.sha(c)
        with self.assertRaisesRegex(ValueError,'replay binding'):
            a.verify(c,h,s,r)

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
