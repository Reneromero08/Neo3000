"""Offline contract, arithmetic and link checks. Does not launch QEMU or a model."""
import argparse
import os
import re
from pathlib import Path
import struct
import subprocess
import sys
import unittest

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
import bridge
import build
import lab

AGS = None


class Plan(unittest.TestCase):
    def test_boot_and_binding(self):
        domain = bytes(range(32))
        data, panel = lab.program(domain, 1)
        self.assertEqual(len(data), 116)
        self.assertEqual(struct.unpack("<8s4I32s2I", data[:64]),
                         (b"HOLO140\0", 1, bridge.OP_NEO, 0, 52, bytes.fromhex(lab.GGUF), 0, 0))
        self.assertEqual(data[64:], struct.pack("<5I", 11, 1, 0, 100, 200) + domain)
        self.assertEqual(panel, lab.digest(struct.pack("<5I", 11, 0, 0, 100, 200) + domain))
        self.assertEqual(lab.program(domain, 2)[1], panel)
        for fields in (dict(head=201), dict(lex=101), dict(layout=1), dict(abi=12)):
            self.assertNotEqual(lab.program(domain, 1, **fields)[1], panel)
        self.assertNotEqual(lab.program(bytes(32), 1)[1], panel)
        with self.assertRaises(ValueError):
            lab.program(bytes(31), 1)

    def test_no_unreviewed_input(self):
        with self.assertRaisesRegex(ValueError, "hash"):
            bridge.adapt(b"changed", bridge.FROZEN["SHA"])


class LabSource(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not AGS:
            raise unittest.SkipTest("pass --ags to exercise the Lab adapter")
        cls.raw = AGS.read_bytes()
        cls.pin = bridge.FROZEN["SHA"]

    def test_registry(self):
        _, table = bridge.adapt(self.raw, self.pin, (2,), (401,), (1,))
        self.assertEqual(set(table), set(range(1, 41)) - {2, 18} | {401})
        self.assertEqual(table[1], "neo_leaf_1")
        for opts in (dict(added=[1]), dict(replace=[401]), dict(disable=[401]),
                     dict(disable=[1], replace=[1]), dict(added=[400, 400]),
                     *[dict(added=[k]) for k in (0, -1, 18, bridge.OP_NEO, 2**32)]):
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                bridge.adapt(self.raw, self.pin, **opts)

    def test_reviewed_extension_and_drift(self):
        # Exercise the adapter with one additional upstream case, in memory only.
        marker = "if (opcode == OP_WALL3_H5_H6)"
        case = "if (opcode == OP_MORE) { run_op_more(" + bridge.ARGS + "); } else "
        extended = ("#define OP_MORE 41U\n" + self.raw.decode().replace(marker, case + marker, 1)).encode()
        self.assertEqual(bridge.adapt(extended, lab.digest(extended).hex())[1][41], "run_op_more")
        swapped = re.sub(rb"(?m)^(#define OP_WALL3_H(?:5_H6|3_TREE) +)([12])U$",
                         lambda m: m[1] + (b"2U" if m[2] == b"1" else b"1U"), self.raw)
        with self.assertRaisesRegex(ValueError, "wire ID"):
            bridge.adapt(swapped, lab.digest(swapped).hex())
        for a, b in [(bridge.DISPATCH, "changed("), ("uint32_t opcode,", "uint64_t opcode,"),
                     ("OP_WALL3_H5_H6", "OP_MOVED"), (marker, "if (x)"),
                     (bridge.SEED, bridge.SEED * 2)]:
            bad = self.raw.replace(a.encode(), b.encode())
            with self.subTest(marker=a), self.assertRaises(ValueError):
                bridge.adapt(bad, lab.digest(bad).hex())


def compile_matrix(out, ags):
    lex, rows, tiles = build.DEFAULT
    images = {}
    for name, trio in (("mini", build.DEFAULT), ("lex", [lex]), ("rows_tiles", [rows, tiles]),
                       ("lex_rows", [lex, rows]), ("lex_tiles", [lex, tiles])):
        images[name] = build.build(out/name, trio)
    if ags:
        example = HERE / "examples/sum.c"
        images["full"] = build.build(out/"full", [], ags, original=True)
        images["both"] = build.build(out/"both", build.DEFAULT, ags)
        images["example"] = build.build(out/"example", build.DEFAULT, ags,
                                        disable=[2], add=[(401, example)], replace=[(1, example)])
        lab.need(set(images) == lab.IMAGES, "deployment inventory")
    for name, r in images.items():
        if name != "full":
            lab.need(r["objects"]["runtime.o"] == images["mini"]["objects"]["runtime.o"],
                     "runtime changes with selection")
        print(name, r["elf"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="managed disk scratch")
    parser.add_argument("--ags", type=Path)
    args = parser.parse_args()
    AGS = args.ags
    if not unittest.main(argv=[sys.argv[0]], exit=False, verbosity=2).result.wasSuccessful():
        sys.exit(1)
    out = build.disk_directory(args.out)
    env = dict(os.environ, TMPDIR=str(out), TMP=str(out), TEMP=str(out))
    native = out / "abi-native"
    subprocess.run(["gcc", "-I", HERE, "-std=c11", "-Wall", "-Wextra", "-Werror",
                    "-Wno-unused-function", "-fno-strict-aliasing", "-O2",
                    HERE / "tests/native.c", *build.DEFAULT, "-o", native], check=True, env=env)
    subprocess.run([sys.executable, "-IB", ROOT / "scripts/test_qtape.py",
                    "--native", native, "Arithmetic"], check=True, env=env)
    compile_matrix(out, AGS)
