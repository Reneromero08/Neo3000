import hashlib
import json
from pathlib import Path
import unittest

import qualify
import runtime as rt


class Guarded(unittest.TestCase):
    def test_masks(self):
        for label, mask in [("A_True", 0), ("B_False", 0), ("B_True", 15),
                            ("C_True", 15), ("coupled", 9)]:
            case = qualify.expected(label)
            self.assertEqual(case["guard"]["dense_fallback_mask"], mask)
            raw = qualify.fixture(label)
            self.assertEqual(len(raw), 5984)
            self.assertEqual(raw[-32:], hashlib.sha256(raw[16:2064]).digest())
        b = qualify.expected("B_True")
        self.assertEqual(b["selected_coordinate_7"], [790, 152, 29, 6])
        self.assertEqual(b["raw_coordinate_7"], [0]*4)
        c = qualify.expected("coupled")
        self.assertNotEqual(c["raw_step_sha256"][1], c["guard"]["factored_step_sha256"][1])

    def test_rebinding(self):
        known = dict(packet="x", receipt=dict(initrd_sha256="x", rows=["abc"]))
        qualify.migrated(rt, known, dict(initrd_sha256="y", rows=["abc"]), "y")
        for bad in (dict(initrd_sha256="z", rows=["abc"]),
                    dict(initrd_sha256="y", rows=["abd"]), known["receipt"]):
            with self.assertRaises(ValueError):
                qualify.migrated(rt, known, bad, "y")

    def test_registry(self):
        def reg(rows):
            return dict(modules=rows, n_registered_modules=len(rows),
                        stage_commit_version=1, hardening_version=151)
        stock = reg([dict(op=x) for x in range(57)])
        entries = [dict(op=addr, name=rt.NAMES[addr], lo=0, hi=3071, sc=3072, br=0,
                        bw=0, cp=0, receipt_op=op, payload_sha256=True, full_tape=True)
                   for op, addr in rt.TRANSPORT.items()]
        mixed = reg(stock["modules"]+entries)
        rt.check_registry(stock, mixed)
        for key in ("receipt_op", "payload_sha256", "hi", "full_tape", "op", "name"):
            bad = reg(mixed["modules"][:-1]+[dict(entries[-1], **{key: 0})])
            with self.assertRaises(ValueError):
                rt.check_registry(stock, bad)

    def test_build_identity(self):
        images = json.loads(Path(__file__).with_name("manifest.json").read_bytes())["images"]
        self.assertEqual(images["mixed.elf"], rt.MIXED)
        self.assertEqual(images["holo_vm_v15_1_modular.elf"], rt.STOCK)
        self.assertEqual(rt.sha(Path(rt.__file__).read_bytes()), qualify.RUNTIME)
