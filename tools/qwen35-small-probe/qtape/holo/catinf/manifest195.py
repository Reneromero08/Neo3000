#!/usr/bin/env python3
import hashlib
import json
import sys
from pathlib import Path

HOLO = Path("tools/qwen35-small-probe/qtape/holo")
CATINF = HOLO / "catinf"
LOOP = HOLO / "loop"

GUEST = "c4076b4d795d5b604a9f93651925e8410fb57374f7cbd008cf2dbd304cf55df2"
NATIVE = "22cd74aa1dd95d5bfba78bf91d8b301ed7c6de42650e3e594754b239729d8d64"

catcas = CATINF / "catcas.py"
if not catcas.is_file():
    catcas = LOOP / "catcas.py"

files = [
    Path("TASKS.md"),
    Path("lab/MISSION.md"),
    Path("scripts/neo_mission.py"),
    Path("lab/neo-loop-189-live.json"),
    CATINF / "live.py",
    CATINF / "audit195.py",
    CATINF / "build.py",
    CATINF / "build_exact.py",
    CATINF / "exact.py",
    CATINF / "exact_test.c",
    CATINF / "fixed_test.c",
    CATINF / "model.h",
    CATINF / "guest.c",
    catcas,
    LOOP / "loop.h",
    LOOP / "model.h",
    LOOP / "attention.h",
    LOOP / "guest.c",
    HOLO / "guarded" / "word.h",
    HOLO / "guarded" / "runtime.py",
    HOLO / "block" / "math32.h",
    HOLO / "natural" / "build16.py",
    HOLO / "natural" / "natural.c",
]

sources = {}
for path in files:
    sources[path.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()

live_rel = (CATINF / "live.py").as_posix()
manifest = {
    "stage": "OP195",
    "mode": "qualify",
    "arm": "live",
    "controller": sources[live_rel],
    "binaries": {
        "guest": GUEST,
        "native": NATIVE,
    },
    "sources": sources,
}

sys.stdout.write(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
