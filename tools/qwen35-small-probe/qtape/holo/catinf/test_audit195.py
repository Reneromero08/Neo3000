import copy, hashlib, json, os, subprocess, sys, unittest, uuid
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(HERE))
import audit195
AUDIT, OLD, MISSION = HERE / "audit195.py", ROOT / "lab/neo-loop-189-live.json", ROOT / "lab/mission.json"
TMP = Path(os.environ["TMPDIR"])

def wire(vm):
    return (b"Q" + b"".join(bytes.fromhex(s) for s in vm["header"] + vm["trace"])
            + bytes.fromhex(vm["final"]) + b"QEMU_JSON_BEGIN\n"
            + json.dumps(vm["receipt"], separators=(",", ":")).encode()
            + b"\nQEMU_JSON_END\n")

def flip(s):
    return ("0" if s[0] != "0" else "1") + s[1:]

class Audit195Test(unittest.TestCase):
    def setUp(self):
        raw = MISSION.read_bytes()
        man = json.loads(raw)
        rec = json.loads(OLD.read_text())
        rec.update(contract=hashlib.sha256(raw).hexdigest(),
                   controller=man["controller"], binaries=man["binaries"],
                   mode=man["mode"], arm=man["arm"])
        vm = rec["vm"]
        req_sha = audit195.packet_parts(195)[1]
        vm["header"][0] = req_sha.hex() if isinstance(req_sha, bytes) else req_sha
        old_receipt = vm["receipt"]
        vm["receipt"] = {"opcode": 195, "before": old_receipt["before"],
                         "after": old_receipt["after"], "error": old_receipt["error"]}
        self.rec = rec
        self.refresh(rec)

    def refresh(self, rec):
        w = wire(rec["vm"])
        rec["vm"]["wire_bytes"], rec["vm"]["wire_sha"] = len(w), hashlib.sha256(w).hexdigest()

    def run_audit(self, rec):
        path = TMP / f"op195-{os.getpid()}-{uuid.uuid4().hex}.json"
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(rec, f)
        return subprocess.run([sys.executable, "-IB", str(AUDIT), str(path), str(OLD), str(MISSION)],
                              cwd=ROOT, capture_output=True, text=True)

    def test_valid(self):
        r = self.run_audit(self.rec)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_mutations(self):
        for mutate in (
            lambda m: m["vm"]["trace"].__setitem__(0, flip(m["vm"]["trace"][0])),
            lambda m: m["vm"].__setitem__("final", flip(m["vm"]["final"])),
            lambda m: m.__setitem__("controller", flip(m["controller"])),
        ):
            m = copy.deepcopy(self.rec)
            mutate(m)
            self.refresh(m)
            self.assertNotEqual(self.run_audit(m).returncode, 0)

if __name__ == "__main__":
    unittest.main()
