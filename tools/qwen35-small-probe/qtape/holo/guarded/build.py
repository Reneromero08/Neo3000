"""Reproduce the guarded Lab image and NEO adapter. No Lab runner or boot."""
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from types import ModuleType
from typing import Any, Dict

REGRESSION = "0ef1fe6766f0863b42e5c6dcfb3f131fdce13a69dd079aab44608d9a0170a5a2"
FOCUSED = "0b635432deb61fe3c91aab10e0ce8cf5aa3030f1603fba6168484bab618dce11"
ROOT = Path(__file__).resolve().parents[5]


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def checked(p, expected):
    require(not p.is_symlink(), p.name)
    raw = p.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected, p.name)
    return raw


def inputs(bridge):
    suite, core = bridge/"audit_v15_1", bridge/"v11_modular_core"
    report = json.loads(checked(suite/"guarded_regression_receipt.json", REGRESSION))
    focused = json.loads(checked(suite/"guarded_feedback_receipt.json", FOCUSED))
    require(report["build"] == focused["elf_sha256"], "inconsistent releases")
    manifest = {}
    for table in (report["full_source_sha256"], report["host_sources"], focused["sources"],
                  {"regression.py": report["checks_sha256"],
                   "unite_4pillars_grand_v15_1.py": report["runner_sha256"]}):
        for name, digest in table.items():
            require(manifest.setdefault(name, digest) == digest, "source conflict")
            found = [d/name for d in (core, suite, bridge) if (d/name).is_file()]
            require(len(found) == 1, name)
            checked(found[0], digest)
    require(len(manifest) == 29, "incomplete source inventory")
    return report, manifest


def compile_images(bridge, target):
    require(__debug__ and sys.dont_write_bytecode, "run with -IB and without -O")
    t = Path(os.environ["TMPDIR"]).resolve(strict=True)
    fs = subprocess.check_output(["findmnt", "-n", "-o", "FSTYPE", "-T", t], text=True).strip()
    require(t.name == "payload" and "Scratch" in t.parts and fs not in {"tmpfs", "ramfs", ""}
            and target.resolve().parent == t, "use a fresh managed disk build path")
    report, manifest = inputs(bridge)
    core = bridge/"v11_modular_core"
    driver = bridge/"unite_4pillars_grand_v15_1.py"
    # Import only compilation definitions. The full Lab entry point also owns KVM.
    tree = ast.parse(checked(driver, report["runner_sha256"]))
    body = [node for node in tree.body
            if (isinstance(node, ast.FunctionDef) and
                node.name in ("compile_vm_v151", "audit_instructions"))
            or (isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id in ("CFLAGS_V151", "V10_EXPECTED_SHA"))]
    require(len(body) == 4, "build interface")
    h = ModuleType("release")
    h.__dict__.update(globals(), V11_DIR=core,
                      V10_C_SRC=bridge/"holo_qemu_unified_4pillar_vm_v10.c")
    exec(compile(ast.Module(body=body, type_ignores=[]), str(driver), "exec"), h.__dict__)
    neo = ModuleType("adapter")
    path = core/"neo_v15_link.py"
    neo.__file__ = str(path)
    os.environ["NEO_ROOT"] = str(ROOT)
    exec(compile(checked(path, manifest[path.name]), str(path), "exec"), neo.__dict__)
    target.mkdir()
    stock = h.compile_vm_v151(target)
    mixed = neo.build(h, stock)
    require(stock["elf_sha256"] == report["build"] and
            mixed["elf_sha256"] == report["neo"]["image"] and
            mixed["unit_sha256"] == report["neo"]["external_unit"] and
            neo.NEO_PIN == report["neo"]["source"], "build drift")
    images = {n: report["images"][n] for n in
              ("holo_vm_v15_1_modular.elf", "v11_4tu_backcompat.elf", "mixed.elf")}
    for name, digest in images.items():
        checked(target/name, digest)
    require(inputs(bridge) == (report, manifest), "drift during build")
    print(json.dumps(dict(regression=REGRESSION, focused=FOCUSED,
                          sources=manifest, images=images, adapter=mixed["unit_sha256"],
                          neo=neo.NEO_PIN, helper=neo.HELPER_PIN), sort_keys=True, indent=2))
    return h, stock, mixed


if __name__ == "__main__":
    compile_images(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]))
