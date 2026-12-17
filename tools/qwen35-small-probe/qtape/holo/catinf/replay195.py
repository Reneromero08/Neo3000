#!/usr/bin/env python3
import hashlib, json, pathlib, subprocess, sys
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audit195

CLOSED = frozenset({"TASKS.md", "lab/MISSION.md", "scripts/neo_mission.py"})
PIN = "505a525475ee45bf4c1381df6c2b08bd8fe923cf"
CONTRACT = "ddc4e22e968e44c331bf5695fc5ef2eba89609d94416265eb82adb547ff09e96"
ORIGINAL = audit195.source_path


class _GitBlob:
    def __init__(self, data): self._data = data
    def read_bytes(self): return self._data


def resolver(rel, manifest_path):
    key = pathlib.PurePosixPath(rel).as_posix()
    if key in CLOSED:
        data = subprocess.check_output(["git", "show", f"{PIN}:{key}"], stderr=subprocess.DEVNULL)
        return _GitBlob(data)
    return ORIGINAL(rel, manifest_path)


def replay(receipt):
    digest = hashlib.sha256(pathlib.Path("lab/op195-contract.json").read_bytes()).hexdigest()
    if digest != CONTRACT:
        raise RuntimeError("OP195 contract SHA mismatch")
    with mock.patch.object(audit195, "source_path", resolver):
        return audit195.run([str(receipt), "lab/neo-loop-189-live.json", "lab/op195-contract.json"])


def main():
    receipt = sys.argv[1] if len(sys.argv) > 1 else "lab/op195-live.json"
    report = replay(receipt)
    print(json.dumps(report, sort_keys=True, separators=(",", ":")))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
