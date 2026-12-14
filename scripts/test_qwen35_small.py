"""Offline guard tests. No model, systemd jobs, writes or child processes."""

import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qwen35_small as q


UNIT = "neo-q35-" + "a" * 32 + ".service"
GROUP = q.CGROOT / "user.slice" / UNIT
GOOD = "some avg10=2.99 avg60=1\nfull avg10=0.99 avg60=1\n"
EVENTS = "max 0\noom 0\noom_kill 0\nhigh 0\n"
MODEL = "/nonexistent/with spaces/$MODEL.gguf"


def snapshot(anon=1, file=2):
    return {"anon": anon, "file": file, "peak_bytes": 42}


class Budget(unittest.TestCase):
    def test_pressure_values(self):
        self.assertEqual(q.parse_pressure(GOOD), {"some": 2.99, "full": 0.99})
        for bad in ["NaN", "inf", "-1", "101", "", "0 avg10=0"]:
            with self.subTest(bad=bad), self.assertRaises((ValueError, RuntimeError)):
                q.parse_pressure(GOOD.replace("2.99", bad))
        for text in [GOOD * 2, "", GOOD.splitlines()[0], GOOD.replace("some", "unknown")]:
            with self.assertRaises(RuntimeError):
                q.parse_pressure(text)

    def test_host_floor_and_psi_boundaries(self):
        budget = 14 * q.GIB
        def check(kb, raw=GOOD):
            with patch.object(Path, "read_text", side_effect=[f"MemAvailable: {kb} kB\n", raw]):
                q.host_check(q.START)
        check(budget // 1024)
        for kb, raw in [(budget // 1024 - 1, GOOD), (budget, GOOD.replace("2.99", "3")),
                        (budget, GOOD.replace("0.99", "1")), ("bad", GOOD)]:
            with self.assertRaises(RuntimeError):
                check(kb, raw)

    def test_parent_headroom(self):
        for key in ("memory.high", "memory.max"):
            values = {"memory.high": "max", "memory.max": "max", key: str(q.REFERENCE.maximum),
                      "memory.current": "1"}
            with patch.object(q, "read", side_effect=lambda g, k: values[k]):
                q.parent_budget(GROUP, q.REFERENCE.maximum - 1)
                with self.assertRaises(RuntimeError):
                    q.parent_budget(GROUP, q.REFERENCE.maximum)

    def test_counter_refusal(self):
        good = {"memory.current": "10", "memory.peak": "11", "memory.events": EVENTS}
        for key in ("memory.current", "memory.peak"):
            for value in [str(q.REFERENCE.stop), "max", "-3", "1.5"]:
                values = {**good, key: value}
                with patch.object(q, "read", side_effect=lambda g, k: values[k]), self.assertRaises(RuntimeError):
                    q.sample(GROUP, False)
        for event in ["max", "oom", "oom_kill"]:
            values = {**good, "memory.events": EVENTS.replace(event + " 0", event + " 1")}
            with patch.object(q, "read", side_effect=lambda g, k: values[k]), self.assertRaises(RuntimeError):
                q.sample(GROUP, False)

    def test_missing_signals(self):
        with patch.object(q, "read", return_value="0"), self.assertRaises((RuntimeError, ValueError)):
            q.sample(GROUP, False)
        with patch.object(Path, "read_text", side_effect=OSError), self.assertRaises(OSError):
            q.host_check(q.RESERVE)

    def test_tighter_pilot_stop(self):
        values = {"memory.current": "1", "memory.peak": str(11 * q.GIB // 4)}
        with patch.object(q, "read", side_effect=lambda g, k: values[k]), self.assertRaisesRegex(
                RuntimeError, "approaching hard memory limit"):
            q.sample(GROUP, False, q.PILOT)


class Containment(unittest.TestCase):
    def test_require_membership(self):
        for line in ("", "1:name=systemd:/bad", "0::/other.service", "0::/../" + UNIT,
                     "0::/" + UNIT + "\n0::/other"):
            with patch.object(Path, "read_text", return_value=line), self.assertRaises(RuntimeError):
                q.verify_group(UNIT)

    def test_every_limit_is_enforced(self):
        with patch.object(Path, "read_text", return_value="0::/user.slice/" + UNIT):
            values = q.REFERENCE.limits
            with patch.object(q, "read", side_effect=lambda group, k: values[k]):
                self.assertEqual(q.verify_group(UNIT), GROUP)
                for key in q.REFERENCE.limits:
                    values = {**q.REFERENCE.limits, key: "max"}
                    with self.subTest(key=key), self.assertRaises(RuntimeError):
                        q.verify_group(UNIT)

    def test_pilot_refuses_reference_budget(self):
        with patch.object(Path, "read_text", return_value="0::/user.slice/" + UNIT), \
             patch.object(q, "read", side_effect=lambda group, k: q.REFERENCE.limits[k]):
            with self.assertRaisesRegex(RuntimeError, "memory.max"):
                q.verify_group(UNIT, q.PILOT)

    def test_pilot_argv(self):
        cmd = q.command(UNIT, ["--check", "--model", MODEL], q.PILOT)
        self.assertIn("--property=MemoryMax=3072M", cmd)
        self.assertIn("--property=MemoryHigh=2560M", cmd)
        self.assertIn("--property=MemorySwapMax=0", cmd)
        self.assertEqual(cmd[cmd.index("--variant") + 1], "0.8b")
        self.assertEqual(cmd[-1], MODEL)

    def test_argv_and_environment(self):
        cmd = q.command(UNIT, ["--check", "--model", MODEL])
        self.assertEqual(cmd[-1], MODEL)
        self.assertIn("--expand-environment=no", cmd)
        self.assertIn("--unit=" + UNIT, cmd)
        for prop in ("MemoryMax=6144M", "MemoryHigh=5120M", "MemorySwapMax=0", "RuntimeMaxSec=900s",
                     "TasksMax=48", "OOMPolicy=kill", "CPUQuota=200%", "KillMode=control-group"):
            self.assertIn("--property=" + prop, cmd)
        self.assertIn("-i", cmd)
        self.assertIn("-IB", cmd)
        self.assertEqual(set(q.ENV), {"PATH", "LC_ALL", "OMP_NUM_THREADS"})

    def test_no_unguarded_fallback(self):
        for code in [1, -9, 137]:
            job = subprocess.CompletedProcess([], code, stdout=b"{}")
            with patch.object(q.PROBE.__class__, "is_file", return_value=True), \
                 patch.object(q.os, "access", return_value=True), \
                 patch.object(subprocess, "run", return_value=job) as start, \
                 patch.object(q, "supervise") as local, self.assertRaises(RuntimeError):
                try:
                    q.main(["--guard-test"])
                finally:
                    self.assertEqual(start.call_count, 1)
                    local.assert_not_called()

    def test_refuse_invalid_flags_and_outputs(self):
        with patch.object(subprocess, "run") as start:
            for args in (["--guard-test", "--model", MODEL], ["--check"], ["--check", "--model", "rel"],
                         ["--run", str(q.ROOT / "out.json"), "--model", MODEL],
                         ["--run", str(q.ROOT / "lab/predecessor-evidence-locks.json"), "--model", MODEL]):
                with self.assertRaises(RuntimeError):
                    q.main(args)
            start.assert_not_called()

    def test_host_refusal_precedes_job(self):
        with patch.object(q, "host_check", side_effect=RuntimeError) as check, \
             patch.object(subprocess, "run") as start:
            with self.assertRaises(RuntimeError):
                q.main(["--check", "--model", MODEL])
            check.assert_called_once_with(14 * q.GIB)
            start.assert_not_called()


class Supervision(unittest.TestCase):
    def test_stops_child_on_pressure_and_timeout(self):
        for timeout in (False, True):
            child = Mock()
            child.poll.return_value = None
            child.wait.side_effect = [subprocess.TimeoutExpired("child", 2), 0]
            with patch.object(subprocess, "Popen", return_value=child), \
                 patch.object(q.time, "monotonic", side_effect=[0, 871 if timeout else 1]), \
                 patch.object(q, "sample", side_effect=[snapshot(), RuntimeError("pressure")]):
                with self.assertRaisesRegex(RuntimeError, "timeout" if timeout else "pressure"):
                    q.supervise(GROUP, ["--run", MODEL])
            child.terminate.assert_called_once()
            child.kill.assert_called_once()
            child.communicate.assert_not_called()

    def test_final_sample_and_exit_gate(self):
        for rc, late_stop in ((0, False), (0, True), (137, False)):
            child = Mock()
            child.returncode = child.poll.return_value = rc
            child.communicate.side_effect = [subprocess.TimeoutExpired("child", 0.2),
                                             (b'{"status":"last_row_signal","variant":"2b"}', None)]
            final = RuntimeError("pressure") if late_stop else snapshot()
            with patch.object(subprocess, "Popen", return_value=child) as launch, \
                 patch.object(q, "sample", side_effect=[snapshot(), snapshot(5, 25), snapshot(15, 10), final]):
                if late_stop or rc:
                    with self.assertRaises(RuntimeError):
                        q.supervise(GROUP, ["--run", MODEL])
                else:
                    report = q.supervise(GROUP, ["--run", MODEL])
                    self.assertEqual(report["guard"]["peak_bytes"], 42)
                    self.assertEqual(report["guard"]["sampled_max_bytes"], {"anon": 15, "file": 25})
                self.assertEqual(launch.call_args.args[0], [str(q.PROBE), "--run", MODEL, "2b"])
                self.assertEqual(launch.call_args.kwargs["env"], q.ENV)
                child.kill.assert_not_called()

    def test_no_commit_on_failed_or_mismatched_service(self):
        for rc in (0, 1):
            data = json.dumps({"mode": "--run", "guard": {"unit": "other"}, "result": {}})
            job = subprocess.CompletedProcess([], rc, stdout=data)
            with patch.object(q, "host_check"), patch.object(Path, "is_file", return_value=True), \
                 patch.object(q.os, "access", return_value=True), patch.object(subprocess, "run", return_value=job), \
                 patch.object(q, "publish") as publish:
                with self.assertRaises(RuntimeError):
                    q.main(["--model", MODEL, "--run", str(q.ROOT / "lab/mock-guard-test.json")])
                publish.assert_not_called()

    def test_native_profile_mismatch(self):
        child = Mock()
        child.returncode = child.poll.return_value = 0
        child.communicate.return_value = (b'{"variant":"2b"}', None)
        with patch.object(subprocess, "Popen", return_value=child), \
             patch.object(q, "sample", side_effect=[snapshot(), snapshot(), snapshot()]), \
             self.assertRaisesRegex(RuntimeError, "wrong native model"):
            q.supervise(GROUP, ["--check", MODEL], q.PILOT)

    def test_staged_verification_and_no_clobber(self):
        receipt = {"result": {"schema": "neo.qwen35.small.v1", "all_sequences_closed": True}}
        expected = (json.dumps(receipt, indent=2) + "\n").encode()
        for staged in (b"partial", expected):
            out = Mock()
            out.open.side_effect = FileExistsError
            stage = out.with_name.return_value
            stage.open.return_value = unittest.mock.MagicMock()
            stage.read_bytes.return_value = staged
            with patch.object(q.os, "fsync"), patch.object(q.os, "rename") as rename:
                if staged == expected:
                    with self.assertRaises(FileExistsError):
                        q.publish(receipt, out)
                    out.open.assert_called_once_with("xb")
                else:
                    with self.assertRaisesRegex(RuntimeError, "staged result mismatch"):
                        q.publish(receipt, out)
                    out.open.assert_not_called()
                rename.assert_not_called()


if __name__ == "__main__":
    unittest.main()
