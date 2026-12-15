"""Check the emulated transducer independently of inference. No model loading."""
from collections import Counter, defaultdict
import itertools
import json
from pathlib import Path
import struct
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from catcas_job import EXPERIMENT, STARTUP, ARMS
from check_catcas import PREDECESSOR, REPORT, STARTUP_REPORT, evaluate, NEW_PAIR, sha


def words():
    """Exhaustively evaluate question choices under a uniform source prior."""
    alphabet = range(4)
    for f, g in itertools.product(itertools.permutations(alphabet), repeat=2):
        def ask(i, pair):
            a, b = pair
            v = f[i]
            return g[b if v == a else a if v == b else v]

        a, b, c = (ask(i, (0, i+1)) for i in range(3))
        tail = (((0, 3), (1, 3)) if a == b != c else
                ((0, 2), (1, 2)) if a == c != b else
                ((0, 1), (1, 2)) if b == c != a else ((0, 1), (0, 2)))
        replies = (a, b, c) + tuple(ask(3, q) for q in tail)
        yield sum(v << (2*i) for i, v in enumerate(replies)), f, g


def run_guest(emulator, program, factors, model, lab):
    from catcas_factors import embedding_rows, encode, fit
    import numpy as np

    rows = embedding_rows(model)
    packet = factors.read_bytes()
    if encode(*fit(lab, rows)) != packet:
        raise RuntimeError("factor mismatch")
    data = packet[8 + struct.unpack_from("<Q", packet)[0]:]
    command = [str(emulator), str(program)]
    subprocess.run(command + ["--self-test"], check=True, timeout=30)
    order = b"01234567"
    commands = order + b"F" + order + b"FG" + order + b"U32107654" + order + b"X"
    # Probe every valid word with a different process. Guest output must agree
    # with original BF16 weights for all five states and in the exact wire order.
    for code, f, g in words():
        raw = subprocess.check_output(command, input=data + struct.pack("<H", code) + commands, timeout=5)
        if len(raw) != 40 * 4096 + 10 or struct.unpack_from("<HQ", raw, len(raw) - 10) != (code, 3):
            raise RuntimeError("missing exact return")
        j = tuple(4 + v for v in g)
        altered = tuple(j[k] for k in (1, 3, 0, 2))
        indexes = f + j + f[::-1] + j + f + altered + f[::-1] + j[::-1] + f + j
        expected = rows[list(indexes)].astype("<f4")
        actual = np.frombuffer(raw, dtype="<f4", count=40*1024).reshape(40, 1024)
        np.testing.assert_array_equal(actual.view("<u4"), expected.view("<u4"))
    for invalid in (bytes(2) + b"0X", b"\xff\xff0X",
                    struct.pack("<H", next(words())[0]) + b"FX"):
        attempt = subprocess.run(command, input=data + invalid, capture_output=True, timeout=5)
        if attempt.returncode != 1 or attempt.stdout:
            raise RuntimeError("unexpected release")
    print("576 histories, 23,040 exact vectors, 1,728 returns, three refusal paths")


def example():
    # Only the offline scorer sees these historical labels. This is a synthetic
    # resource receipt for exercising the scorer, never a result.
    data = json.loads(PREDECESSOR.read_bytes())
    device = {"backend": "Vulkan+CPU", "device": "GTX 1050"}
    data.update(id=EXPERIMENT, returncode=0, preflight=dict(device, bf16_test="passed"),
                deployment={"commit": "a" * 40, "backend": device["backend"],
                            "files": {k: {"sha256": "b" * 64} for k in
                                      ("worker", "port", "factors", "qemu", "driver", "display", "icd")}})
    data["guard"].update(cpu_set=list(range(6)), child_peak_rss_bytes=100, min_available_bytes=8 << 30,
                         limits={k: "max" for k in ("memory.max", "memory.high", "memory.swap.max")})
    data["result"].update(schema="neo.catcas.port.v1", backend=device["backend"], device=device,
                          gpu_tensor_bytes=1 << 30, threads=6, projected_vectors=40,
                          adaptive_probes=5, nonzero_toggles=4)
    return data


class TestPort(unittest.TestCase):
    def test_sealed_cold_and_practice_evidence(self):
        self.assertEqual(sha(STARTUP_REPORT), "3cd740de16faa896ee5e5b7528ead3d4df590b02bf98accbbd614ad971c57bed")
        self.assertFalse(evaluate(json.loads(REPORT.read_bytes()))["exact_pass"])
        packet = json.loads(STARTUP_REPORT.read_bytes())
        grade = evaluate(packet)
        self.assertTrue(grade["startup_supported"])
        arms = packet["arms"]
        initial = arms["cold_native"]["result"]["prefix_before"]
        for trial in arms.values():
            self.assertEqual(trial["result"]["prefix_before"], initial)
            self.assertEqual(trial["guard"]["pinned_cpus_seen"], list(range(6)))
            self.assertEqual(trial["guard"]["swap_peak_bytes"], 0)
        for stage in ("f", "g"):
            self.assertEqual(arms["cold_native"]["result"]["cases"]["direct_joint"][stage],
                             arms["cold_projected"]["result"]["cases"]["joint"][stage])
        self.assertEqual(arms["practice_native"]["result"]["practice"],
                         arms["practice_projected"]["result"]["practice"])
        self.assertEqual([x["exact_rows"] for x in grade["arms"].values()], [27, 32, 27, 32])

    def test_startup_requires_both_cold_first_stages(self):
        data = example()
        data.update(id=STARTUP, arms={})
        for name in ARMS:
            sample = example()
            r = sample["result"]
            first = "direct_joint" if name.endswith("_native") else "joint"
            r.update(arm=name, first=first, practice=None, schema="neo.catcas.startup.v1")
            if name.startswith("practice"):
                r["practice"] = {"full_sha256": "e" * 64, "tokens": 21,
                                 "candidate_logits": [0, 1, 2, 3]}

            def rows(keys, values, labels, ids):
                return [{"query": k, "candidate_logits": [float(v == c) for c in labels],
                         "top_token": ids[labels.index(v)], "full_sha256": f"{ord(k)*128 + ord(v):064x}"}
                        for k, v in zip(keys, values)]

            for case, records in r["cases"].items():
                f, g = NEW_PAIR[case.removeprefix("direct_") if case != "returned" else "joint"]
                positions = ["JKLM".index(v) for v in f]
                records["f"] = rows("EFGH", f, "JKLM", r["vault_ids"])
                records["g"] = rows(f, [g[i] for i in positions], "ABCD", r["code_ids"])
                if case == "joint":
                    changed = [(i + 1) % 4 for i in positions]
                    records["wrong_feedback"] = rows(["JKLM"[i] for i in changed], [g[i] for i in changed],
                                                       "ABCD", r["code_ids"])
            data["arms"][name] = {"guard": sample["guard"], "result": r, "returncode": 0}
        grade = evaluate(data)
        self.assertTrue(grade["practice_pass"])
        self.assertFalse(grade["startup_supported"])
        for name in ("cold_native", "cold_projected"):
            r = data["arms"][name]["result"]
            r["cases"][r["first"]]["f"][0]["full_sha256"] = "f" * 64
        self.assertTrue(evaluate(data)["startup_supported"])
        data["arms"]["practice_native"]["result"]["cases"]["joint"]["f"][1]["full_sha256"] = "e" * 64
        self.assertFalse(evaluate(data)["startup_supported"])

    def test_budget(self):
        counts = Counter(w for w, _, _ in words())
        self.assertEqual(len(counts), 576)
        self.assertEqual(set(counts.values()), {1})
        self.assertLess(4**4, len(counts))
        self.assertTrue(set(counts).isdisjoint({0, 341, 682, 1023}))

    def test_pinned_finish_vs_blind_tail(self):
        # Count histories uniquely resolved by a pair of fixed follow-up probes,
        # including a best fixed pair chosen with access to the full prior.
        choices = list(itertools.combinations(range(4), 2))
        by_pair = defaultdict(Counter)
        for w, f, g in words():
            for pair in itertools.combinations(choices, 2):
                responses = tuple(g[b if f[3] == a else a if f[3] == b else f[3]] for a, b in pair)
                by_pair[pair][(w & 63, responses)] += 1
        best = max(sum(n == 1 for n in counts.values()) for counts in by_pair.values())
        self.assertLess(best, 576)
        print("Best fixed pair of follow-ups:", best, "/ 576")

    def test_stale_or_shifted_feedback(self):
        data = example()
        self.assertTrue(evaluate(data)["exact_pass"])
        cases = data["result"]["cases"]
        cases["changed_f"] = {k: cases["joint"][k] for k in ("f", "g")}
        self.assertFalse(evaluate(data)["exact_pass"])
        data = example()
        data["result"]["cases"]["joint"]["g"][0]["query"] = "J"
        with self.assertRaisesRegex(RuntimeError, "feedback"):
            evaluate(data)

    def test_missing_gpu_or_damaged_receipt(self):
        for path, bad in [(("result", "gpu_tensor_bytes"), 0), (("guard", "events", "oom_kill"), 1),
                          (("result", "word_returned"), False), (("result", "projected_vectors"), 39),
                          (("result", "prefix_after", "kv_rows"), -1), (("preflight", "bf16_test"), "fail")]:
            data = example()
            obj = data
            for key in path[:-1]:
                obj = obj[key]
            obj[path[-1]] = bad
            with self.assertRaises(RuntimeError):
                evaluate(data)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--guest"]:
        run_guest(*map(Path, sys.argv[2:]))
    else:
        unittest.main()
