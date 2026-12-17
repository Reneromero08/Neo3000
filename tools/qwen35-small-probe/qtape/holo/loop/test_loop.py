"""Offline regression tests for OP189 evidence and review boundaries."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import audit as a

BRING='a98f157e515a3dad1d596afcf3e493e3b5baaee2'
QUALIFY='f95a5940f93c508d342ba7a4bf1ad9ebd1bbc2bf'


class Bringup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract=a.frozen(BRING)
        cls.data=a.load('bringup')

    def test_regression(self):
        self.assertEqual(a.digest((a.PREFIX/'neo-loop-189-bringup.json').read_bytes()),
                         '75b7699a1f223a6360f097242f328f3a2f86db8461ff2fef9d26d945e8e15bb6')
        self.assertEqual(a.verify(self.contract,self.data)['live']['changed'],0)

    def test_model_budget(self):
        self.assertEqual(18*43164288 + 6*36710400 + 4096,997223680)
        self.assertEqual((1024+6*256+1024)*4,14336)
        self.assertLess(32*(1<<20) + 72*(1<<20) + 997223680,1200*(1<<20))
        self.assertEqual(18*256*1024,18*255*1024+17*1024+1024)

    def test_artifact_binding(self):
        build=json.loads((HERE/'build_receipt.json').read_text())
        artifacts=self.data['live']['binaries']
        self.assertEqual(build['reference']['artifacts']['worker'],artifacts['native'])
        self.assertEqual(build['inputs']['scalar'],artifacts['scalar'])
        self.assertEqual(build['inspection']['elf'],artifacts['guest'])
        self.assertNotIn('v11_inb',build['inspection']['direct_closure'])
        self.assertEqual({tuple(row[2:]) for row in build['inspection']['io']},
                         {('out','0x3f8'),('outsb','0x3f8'),('in','0x3fd')})

    def test_tampering(self):
        for part in ('native','weights','sealed','wire','exit','size','tape','restore',
                     'scalar','output','oom','controller','mode','input'):
            data=deepcopy(self.data)
            live=data['live']
            vm=live['vm']
            if part=='native': live['reference'][1]='00'*32
            elif part=='weights': vm['header'][1]='01'*32
            elif part=='sealed': vm['trace'][28]='02'*32
            elif part=='wire': vm['wire_sha']='03'*32
            elif part=='exit': vm['exit']=0
            elif part=='size': vm['wire_bytes']+=4096
            elif part=='tape': vm['receipt']['after']='04'*32
            elif part=='restore': vm['header'][3]='05'*32
            elif part=='scalar': live['scalar'].pop()
            elif part=='output': vm['final']='00'*4096
            elif part=='oom': live['accounting']['oom']=1
            elif part=='controller': live['controller']='06'*32
            elif part=='mode': live['mode']='qualify'
            elif part=='input': vm['header'][0]='07'*32
            with self.subTest(part=part), self.assertRaises(ValueError):
                a.verify(self.contract,data)


class Qualification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract=a.frozen(QUALIFY)
        cls.data=a.load('qualify')

    def test_remote_digests(self):
        pins = {
            'live':'53bf3d7759082b406b281bf72036b98c6d37c9c2f197003170b7a36bf4ef3940',
            'keys':'38757d7fec52abf891208a966c75c6271c3ef93c7b74d3e758ca8c80efca5848',
            'recurrent':'970aa0cc4980ad24b275c12fb3c5c506d835439f438e99e60e1f764ff77ccf20',
            'feedback':'2f4d6e9d76a7781837e17c452b6a224c98b8b1988c8651f51eb4d10d84c5ea19',
            'rescue':'6f41b0e39659035b0bc960e6b542f93f3a4c79187d19301c656378ae42983c72'}
        for arm,h in pins.items():
            self.assertEqual(a.digest((a.PREFIX/f'neo-loop-189-{arm}.json').read_bytes()),h)

    def test_exact_dag(self):
        metrics=a.verify(self.contract,self.data)
        self.assertEqual({k:v['first'] for k,v in metrics.items()},a.FIRST)
        self.assertEqual(json.loads(self.contract)['sources'],json.loads(a.frozen(BRING))['sources'])
        self.assertNotEqual(self.data['live']['vm']['trace'][0],
                            a.load('bringup')['live']['vm']['trace'][0])

    def test_absent_control(self):
        for arm in a.FIRST:
            data=deepcopy(self.data)
            del data[arm]
            with self.subTest(arm=arm), self.assertRaises(ValueError):
                a.verify(self.contract,data)

    def test_reject_wrong_causal_order(self):
        for arm,first in a.FIRST.items():
            data=deepcopy(self.data)
            data[arm]['vm']['trace'][first-1]='cd'*32
            with self.subTest(arm=arm), self.assertRaisesRegex(ValueError,'divergence'):
                a.verify(self.contract,data)

    def test_fake_recovery_and_teacher(self):
        for part in ('owner','teacher','cut','dead','untouched'):
            data=deepcopy(self.data)
            if part=='owner': data['rescue']['vm']=data['live']['vm']
            elif part=='teacher': data['keys']['reference']=data['live']['reference']
            elif part=='cut': data['recurrent']['vm']['header'][4]='ff'*32
            elif part=='dead': data['feedback']['vm']['final']=data['live']['vm']['final']
            else: data['keys']['vm']['header'][5]=data['keys']['vm']['header'][4]
            with self.subTest(part=part), self.assertRaises(ValueError):
                a.verify(self.contract,data)


if __name__=='__main__':
    unittest.main()
