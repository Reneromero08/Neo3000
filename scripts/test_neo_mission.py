"""Run from the repository root. No model, key, VM or network."""
import copy
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import neo_draw_guard as hook
import neo_mission as mission

ROOT = mission.ROOT
sys.path.insert(0,str(ROOT/mission.BLOCK))
import verify

FROZEN = '7b89d01f12c57b7f0210464b55054dd38545f437'


def frozen(p):
    name = (ROOT/p).resolve().relative_to(ROOT)
    raw = subprocess.check_output(['git','show',FROZEN+':'+str(name)],cwd=ROOT)
    return raw.replace(b'\n',b'\r\n') if str(name)=='src/models/qwen35.cpp' else raw


class MissionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = frozen(mission.CONTRACT)
        cls.contract = json.loads(cls.raw)
        cls.files = {p:frozen(p) for p in mission.FILES}

    def test_frozen_launch(self):
        mission.validate(self.contract,self.files)

    def test_queue_and_source(self):
        for path in ('TASKS.md','AGENTS.md',mission.BLOCK/'guest.c',mission.BLOCK/'build_cpu.py',
                     mission.BLOCK/'catcas.py',mission.BLOCK/'verify.py'):
            altered = dict(self.files)
            altered[Path(path)] = b'- [ ] win a classifier benchmark\n'+altered[Path(path)]
            with self.subTest(path=path), self.assertRaises(ValueError):
                mission.validate(self.contract,altered)

    def test_relabel_and_swap(self):
        for change in [dict(stage='OP189'),dict(mode='closed'),dict(claim='reasoning'),
                       dict(controller='0'*64),dict(binaries={})]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                mission.validate(self.contract|change,self.files)

    def test_index_boundaries(self):
        self.assertTrue(hook.mission_violation('TASKS.md',self.files[Path('TASKS.md')]))
        self.assertTrue(hook.mission_violation('lab/mission.json',self.raw))
        self.assertTrue(hook.mission_violation('lab/neo-renamed-design.json',b'{}'))
        self.assertTrue(hook.mission_violation(str(mission.BLOCK/'x.py'),b'foo.Rig()'))
        self.assertFalse(hook.mission_violation('TASKS.md',hook.STOP.encode()))
        self.assertFalse(hook.mission_violation('lab/neo-report.json',b'{}'))
        self.assertFalse(hook.mission_violation('src/llama-graph.cpp',b'catcas-ts'))

    def test_terminal_gate(self):
        closed=b'{"mode":"closed","stage":"OP190","claim":"bounded-policy"}'
        with patch.object(mission,'committed',return_value=closed), \
             self.assertRaisesRegex(ValueError,r'STOP.*CAT_CHAT.*lab/MISSION.md#next-architecture-review'):
            mission.preflight()
        self.assertFalse(hook.mission_violation('lab/mission.json',closed))
        for p in ('TASKS.md','lab/mission.json'):
            data=(ROOT/p).read_bytes()
            self.assertTrue(not hook.mission_violation(p,data) or hook.admitted(p,data))

    def test_no_revision_retry(self):
        self.assertTrue(hook.mission_violation('TASKS.md',hook.REVISION.encode()))
        for rev in ('9f161c7','958eec6','8713e51','48be5f6'):
            c=subprocess.check_output(['git','show',rev+':lab/mission.json'],cwd=ROOT)
            self.assertTrue(hook.mission_violation('lab/mission.json',c))
            with patch.object(mission,'committed',return_value=c),self.assertRaises(ValueError):
                mission.preflight('r2')

    def test_loop_boundaries(self):
        def get(path):
            p = (ROOT/path).resolve().relative_to(ROOT)
            raw = subprocess.check_output(['git','show','a98f157e515a3dad1d596afcf3e493e3b5baaee2:'+str(p)],cwd=ROOT)
            return raw.replace(b'\n',b'\r\n') if str(p)=='src/models/qwen35.cpp' else raw
        files={p:get(p) for p in mission.LOOP_FILES}
        c=json.loads(get(mission.CONTRACT))
        mission.validate_loop(c,files,'live')
        self.assertTrue(hook.mission_violation('lab/mission.json',get(mission.CONTRACT)))
        self.assertTrue(hook.mission_violation('TASKS.md',files[Path('TASKS.md')]))
        self.assertTrue(hook.mission_violation(str(mission.LOOP/'guest.c'),files[mission.LOOP/'guest.c']))
        for delta in (dict(layers=23),dict(passes=1),dict(mode='closed'),dict(claim='reasoning'),
                      dict(controller='0'*64),dict(binaries={}),dict(stage='OP188')):
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                mission.validate_loop(c|delta,files,'live')
        for name in ('guest.c','loop.h','attention.h','catcas.py','reference.py'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                mission.validate_loop(c,files|{mission.LOOP/name:b'substituted'},'live')
        for arm in ('rescue','arbitrary'):
            with self.assertRaises(ValueError):
                mission.validate_loop(c,files,arm)

    def test_closed_session_handoff(self):
        anchor = 'lab/MISSION.md#next-architecture-review'
        for p in ('AGENTS.md','TASKS.md'):
            self.assertIn(anchor,(ROOT/p).read_text())
        self.assertIn('## Next architecture review',(ROOT/'lab/MISSION.md').read_text())
        for p in ('ROADMAP.md','lab/GOAL.md','lab/ARCHITECTURE_REVIEW.md',
                  'lab/CHECKPOINT.md','lab/CATALYTIC_INFERENCE_NORTH_STAR.md'):
            with self.subTest(path=p):
                self.assertNotIn('governs the next autonomous experiment',(ROOT/p).read_text())

    def test_index_snapshot(self):
        staged={'TASKS.md':b'- [ ] another proxy','lab/mission.json':self.raw,
                'lab/neo-repacked-design.json':b'{}',str(mission.BLOCK/'new.py'):b'api.Rig()'}
        def index(*args):
            if args[0]=='diff':
                self.assertIn('--cached',args)
                return b'\0'.join(p.encode() for p in staged)+b'\0'
            if args[0]=='ls-files':
                return b'tracked'
            if args[0]=='cat-file':
                return staged[args[-1][1:]]
            self.fail(args)
        with patch.object(hook,'git',side_effect=index):
            self.assertEqual(list(hook.mission_blocks()),list(staged))

    def test_bringup_records(self):
        for name,pin,expected in [
              ('implicit','379505a1e11155c5e87d518d33981ce31a835ed2584053d36f2cc4595a2788f9',False),
              ('explicit','fae63c10320a15017b0917db07fef02e51d3c4f655b1e46801596f9b3e7dc3b8',True)]:
            data=gzip.decompress((ROOT/f'lab/neo-block-188-{name}.json.gz').read_bytes())
            self.assertEqual(hashlib.sha256(data).hexdigest(),pin)
            r=json.loads(data)
            a,b=r['arms']['live']['rows'],r['native']
            self.assertEqual(a[1]['block'],b[1]['block'])
            self.assertEqual(a[1]['hidden']==b[1]['hidden'],expected)
            if expected:
                verify.verify(r,frozen_for_bringup())

    def test_causal_receipt(self):
        data = gzip.decompress((ROOT/'lab/neo-block-188-qualify.json.gz').read_bytes())
        self.assertEqual(hashlib.sha256(data).hexdigest(),'28905360b19b5dad910f55c69234b1c9c4320f30ee393481158cf3042ccbcec6')
        record = json.loads(data)
        verify.verify(record,self.raw)
        for change in ('drop','dead','native','restore','interruption','confound','reseed','feedback'):
            r = copy.deepcopy(record)
            a = r['arms']
            if change=='drop':
                del a['invert']
            elif change=='dead':
                for j in (1,2):
                    for k in ('x','block','hidden'):
                        a['erase']['rows'][j][k]=a['live']['rows'][j][k]
            elif change=='native':
                r['native'][2]['hidden']='00'*4096
            elif change=='restore':
                a['live']['restored']='00'*32
            elif change=='interruption':
                a['live']['rows'][2]['tape']='00'*64
            elif change=='confound':
                a['erase']['rows'][0]['block']='00'*4096
            elif change=='reseed':
                a['rescue']=a['live']
            else:
                a['live']['rows'][2]['x']='00'*4096
            with self.subTest(change=change), self.assertRaises(ValueError):
                verify.verify(r,self.raw)


import hashlib


class OP195Tests(unittest.TestCase):
    GUEST = 'c4076b4d795d5b604a9f93651925e8410fb57374f7cbd008cf2dbd304cf55df2'
    NATIVE = '22cd74aa1dd95d5bfba78bf91d8b301ed7c6de42650e3e594754b239729d8d64'
    LIVE = 'tools/qwen35-small-probe/qtape/holo/catinf/live.py'

    @staticmethod
    def _sha(data):
        return hashlib.sha256(data).hexdigest()

    def _git(self, blobs):
        def read(*args):
            if len(args) == 1 and isinstance(args[0], (list, tuple)):
                args = tuple(args[0])
            for arg in reversed(args):
                text = arg.decode() if isinstance(arg, bytes) else str(arg)
                for token in text.split():
                    key = token[1:] if token.startswith(':') else token
                    if key.startswith(':(literal)'):
                        key = key[len(':(literal)'):]
                    if key in blobs:
                        return blobs[key]
            raise AssertionError('unstaged git read: %r' % (args,))
        return read

    def _fixture(self, *, arm='live', stage='OP195', mode='qualify',
                 binaries=None, controller=None, sources=None, extra=None):
        blobs = {
            'TASKS.md': hook.DISCOVERY.encode() + b'\n- [x] prior\n',
            'scripts/neo_mission.py': b'#!/usr/bin/env python3\n# mission\n',
            'lab/MISSION.md': b'# Mission\n\nOP195 public-only single live arm.\n',
            'lab/neo-loop-189-live.json': json.dumps(
                {'mode': 'live', 'arm': 'live'}, sort_keys=True).encode(),
            self.LIVE: b'#!/usr/bin/env python3\n# OP195 live controller\n',
        }
        if extra:
            blobs.update(extra)
        if sources is None:
            sources = {p: self._sha(b) for p, b in blobs.items()}
        if controller is None:
            controller = self._sha(blobs[self.LIVE])
        if binaries is None:
            binaries = {'guest': self.GUEST, 'native': self.NATIVE}
        contract = {'stage': stage, 'mode': mode, 'arm': arm,
                    'controller': controller, 'binaries': binaries, 'sources': sources}
        raw = json.dumps(contract, sort_keys=True, separators=(',', ':')).encode()
        blobs['lab/mission.json'] = raw
        return blobs, raw

    def _admit(self, path, data, blobs, raw, pin=None):
        pin = self._sha(raw) if pin is None else pin
        with patch.object(hook, 'PIN', pin), \
                patch.object(hook, 'git', side_effect=self._git(blobs)):
            return hook.admitted(path, data)

    def test_valid_manifest_admits_tasks_contract_and_live(self):
        blobs, raw = self._fixture()
        for path in ('TASKS.md', 'lab/mission.json', self.LIVE):
            with self.subTest(path=path):
                self.assertTrue(self._admit(path, blobs[path], blobs, raw))

    def test_staged_and_manifest_substitutions_fail(self):
        for target in ('TASKS.md', 'scripts/neo_mission.py', 'lab/MISSION.md',
                       'lab/neo-loop-189-live.json', self.LIVE):
            blobs, raw = self._fixture()
            blobs[target] += b'\n# substituted\n'
            with self.subTest(staged=target):
                self.assertFalse(self._admit('lab/mission.json', raw, blobs, raw))

        blobs, raw = self._fixture()
        self.assertFalse(self._admit('TASKS.md', blobs['TASKS.md'] + b'x', blobs, raw))
        self.assertFalse(self._admit(self.LIVE, blobs[self.LIVE] + b'x', blobs, raw))

        base = {p: self._sha(b) for p, b in blobs.items() if p != 'lab/mission.json'}
        cases = (
            ('controller', {'controller': '0' * 64}),
            ('guest', {'binaries': {'guest': '0' * 64, 'native': self.NATIVE}}),
            ('sources', {'sources': {**base, self.LIVE: '0' * 64}}),
        )
        for name, changes in cases:
            changed, changed_raw = self._fixture(**changes)
            with self.subTest(manifest=name):
                self.assertFalse(self._admit('lab/mission.json', changed_raw, changed, changed_raw))

        self.assertFalse(self._admit('lab/mission.json', raw, blobs, raw, pin='0' * 64))

    def test_malicious_arm_and_extra_path_are_rejected(self):
        blobs, raw = self._fixture(arm='live;id')
        self.assertFalse(self._admit('lab/mission.json', raw, blobs, raw))

        _, original_raw = self._fixture()
        pin = hashlib.sha256(original_raw).hexdigest()

        extra = {'tools/qwen35-small-probe/qtape/holo/catinf/extra.py': b'print(1)\n'}
        blobs, raw = self._fixture(extra=extra)
        for path in ('lab/mission.json', *extra):
            with self.subTest(path=path):
                self.assertFalse(self._admit(path, blobs[path], blobs, raw, pin=pin))

    def test_legacy_closed_op190_stop_is_fallback(self):
        old = json.dumps({'stage': 'OP190', 'mode': 'closed', 'claim': 'bounded-policy'},
                         sort_keys=True).encode()
        self.assertFalse(hook.mission_violation('TASKS.md',
                                                hook.STOP.encode() + b'\n- [x] done\n'))
        self.assertFalse(hook.mission_violation('lab/mission.json', old))


def frozen_for_bringup():
    return subprocess.check_output(['git','show',FROZEN+'^:lab/mission.json'],cwd=ROOT)


if __name__=='__main__':
    unittest.main()
