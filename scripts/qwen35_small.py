#!/usr/bin/env python3
"""One-shot launcher for the CPU-only Neo dense Qwen3.5 calibration."""

import argparse
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid


SCRIPT = Path(__file__).resolve()
ROOT = SCRIPT.parents[1]
PROBE = ROOT / "build/qwen35-small-cpu/neo-qwen35-small"
BASELINE = ROOT / "lab/qwen35-08b-calibration.json"
BASELINE_SHA256 = "97cf4bae2c6f6084c393b80d64e2b49d0edd625339473036b492a83e2c671f3a"
CGROOT = Path("/sys/fs/cgroup")
GIB = 1 << 30
START = 14 * GIB
RESERVE = 8 * GIB


@dataclass(frozen=True)
class Profile:
    variant: str
    maximum: int
    high: int
    stop: int

    @property
    def limits(self):
        return {
            "memory.max": str(self.maximum), "memory.high": str(self.high),
            "memory.swap.max": "0", "memory.oom.group": "1",
            "pids.max": "48", "cpu.max": "200000 100000",
        }


REFERENCE = Profile("2b", 6 * GIB, 5 * GIB, 11 * GIB // 2)
PILOT = Profile("0.8b", 3 * GIB, 5 * GIB // 2, 11 * GIB // 4)
PROFILES = {p.variant: p for p in (REFERENCE, PILOT)}
PROPERTIES = (
    "MemorySwapMax=0", "OOMPolicy=kill",
    "CPUQuota=200%", "CPUQuotaPeriodSec=100ms", "TasksMax=48", "RuntimeMaxSec=900s", "KillMode=control-group",
    "TimeoutStopSec=3s", "NoNewPrivileges=true", "LimitCORE=0", "Nice=12",
)
ENV = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "OMP_NUM_THREADS": "2"}


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def parse_pressure(raw):
    observed = {}
    for line in raw.splitlines():
        name, *fields = line.split()
        require(name in ("some", "full") and name not in observed, "invalid memory pressure row")
        values = [f[6:] for f in fields if f.startswith("avg10=")]
        require(len(values) == 1, "invalid memory pressure average")
        value = float(values[0])
        require(math.isfinite(value) and 0 <= value <= 100, "invalid memory pressure value")
        observed[name] = value
    require(observed.keys() == {"some", "full"}, "missing memory pressure signal")
    return observed


def host_check(required):
    info = Path("/proc/meminfo").read_text()
    available = re.findall(r"^MemAvailable:\s+([0-9]+) kB$", info, re.MULTILINE)
    require(len(available) == 1, "no reliable MemAvailable")
    size = int(available[0]) * 1024
    require(size >= required, f"only {size / GIB:.2f} GiB available, need {required / GIB:g}")
    psi = parse_pressure(Path("/proc/pressure/memory").read_text())
    require(psi["some"] < 3 and psi["full"] < 1, f"memory pressure too high {psi}")


def read(group, name):
    return (group / name).read_text().strip()


def natural(raw):
    require(raw.isascii() and raw.isdecimal(), "invalid cgroup counter")
    return int(raw)


def verify_group(unit, profile=REFERENCE):
    require(re.fullmatch(r"neo-q35-[0-9a-f]{32}\.service", unit), "unknown service")
    membership = Path("/proc/self/cgroup").read_text().splitlines()
    require(len(membership) == 1 and membership[0].startswith("0::/"), "need unified cgroup v2")
    group = CGROOT / membership[0][4:]
    require(group.name == unit and CGROOT in group.parents and ".." not in group.parts,
            "wrong service cgroup")
    for name, expected in profile.limits.items():
        require(read(group, name) == expected, f"missing or incorrect limit {name}")
    return group


def parent_budget(group, remaining):
    for parent in group.parents:
        if parent == CGROOT:
            break
        for key in ("memory.high", "memory.max"):
            limit = read(parent, key)
            if limit != "max":
                spare = natural(limit) - natural(read(parent, "memory.current"))
                require(spare >= remaining, f"insufficient {key} budget in {parent.name}")


def sample(group, check_host, profile=REFERENCE):
    current = natural(read(group, "memory.current"))
    peak = natural(read(group, "memory.peak"))
    require(max(current, peak) < profile.stop, "approaching hard memory limit")
    events = dict(line.split() for line in read(group, "memory.events").splitlines())
    for name in ("max", "oom", "oom_kill"):
        require(natural(events.get(name, "")) == 0, f"cgroup reported {name}")
    if check_host:
        host_check(RESERVE)
        parent_budget(group, profile.maximum - current)
    stats = dict(line.split() for line in read(group, "memory.stat").splitlines())
    return {"peak_bytes": peak, "events": {key: natural(value) for key, value in events.items()},
            "anon": natural(stats.get("anon", "")), "file": natural(stats.get("file", ""))}


def command(unit, flags, profile=REFERENCE):
    return [
        "/usr/bin/systemd-run", "--user", "--wait", "--collect", "--quiet", "--pipe",
        "--expand-environment=no", "--service-type=exec", "--unit=" + unit,
        f"--property=MemoryMax={profile.maximum >> 20}M", f"--property=MemoryHigh={profile.high >> 20}M",
        *["--property=" + prop for prop in PROPERTIES], "--",
        "/usr/bin/env", "-i", *[k + "=" + v for k, v in ENV.items()],
        "/usr/bin/python3", "-IB", str(SCRIPT), "--_inside", unit, "--variant", profile.variant, *flags,
    ]


def supervise(group, native, profile=REFERENCE):
    check_host = native[0] != "--guard-test"
    maxima = {"anon": 0, "file": 0}

    def observe():
        snapshot = sample(group, check_host, profile)
        for key in maxima:
            maxima[key] = max(maxima[key], snapshot.pop(key))
        return snapshot

    observe()
    start = time.monotonic()
    child = subprocess.Popen([str(PROBE), *native, profile.variant], cwd=ROOT, env=ENV, stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE)
    try:
        while True:
            require(time.monotonic() - start < 870, "probe timeout")
            observe()
            try:
                raw, _ = child.communicate(timeout=0.2)
                break
            except subprocess.TimeoutExpired:
                pass
        final = observe()
        require(child.returncode == 0, f"probe exited with {child.returncode}")
        result = json.loads(raw)
        require(result["variant"] == profile.variant, "wrong native model variant")
        return {"result": result, "mode": native[0],
                "guard": {**final, "sampled_max_bytes": maxima, "unit": group.name, "limits": profile.limits,
                          "wall_seconds": round(time.monotonic() - start, 3)}}
    finally:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=2)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        child.stdout.close()


def publish(receipt, out):
    result = receipt["result"]
    diagnostics = {"--fidelity": ("neo.qwen35.fidelity.v1", 96, 6),
                   "--visibility": ("neo.qwen35.visibility.v1", 30, 6),
                   "--adaptive": ("neo.qwen35.adaptive.v1", 76, 9)}
    schema, queries, cases = diagnostics.get(receipt.get("mode"), ("neo.qwen35.small.v1", 0, 0))
    require(result["schema"] == schema and result["all_sequences_closed"] is True,
            "incomplete probe report")
    if queries:
        require(result["variant"] == PILOT.variant and result["status"] == "observations_complete" and
                len(result["cases"]) == cases and result["query_count"] == queries,
                "incomplete fidelity experiment")
        if receipt["mode"] != "--adaptive":
            receipt["reference_sha256"] = BASELINE_SHA256
    data = (json.dumps(receipt, indent=2, allow_nan=False) + "\n").encode()
    # Match the evidence helper's same-directory FUSE path. Verify the
    # complete bytes before replacing only our own exclusive empty claim.
    digest = hashlib.sha256(data).hexdigest()
    stage = out.with_name(f".{out.name}.{uuid.uuid4().hex}.pending")
    with stage.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    require(hashlib.sha256(stage.read_bytes()).hexdigest() == digest, "staged result mismatch")
    with out.open("xb") as claim:
        identity = os.fstat(claim.fileno())
    current = out.lstat()
    require(os.path.samestat(identity, current) and current.st_size == 0, "output claim changed")
    os.rename(stage, out)
    require(out.read_bytes() == data, "committed result mismatch")
    print(json.dumps({"status": result["status"], "output": str(out),
                      "evidence_sha256": digest, "guard": receipt["guard"]}))


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--guard-test", action="store_true", help="verify live limits with synthetic data")
    actions.add_argument("--check", action="store_true", help="verify the GGUF hash without inference")
    actions.add_argument("--run", type=Path, metavar="OUTPUT", help="load the model and write a new lab result")
    actions.add_argument("--fidelity", type=Path, metavar="OUTPUT",
                         help="0.8b only, observe reversible row exchange without scoring answers")
    actions.add_argument("--visibility", type=Path, metavar="OUTPUT",
                         help="0.8b only, hide and return attention positions on the same allocation")
    actions.add_argument("--adaptive", type=Path, metavar="OUTPUT",
                         help="0.8b only, compare two neural lookups from adaptive and direct sources")
    parser.add_argument("--variant", choices=PROFILES, default="2b", help="pinned BF16 model (default 2b)")
    parser.add_argument("--model", type=Path, help="absolute path to the selected BF16 GGUF")
    parser.add_argument("--_inside", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    profile = PROFILES[args.variant]
    if args.guard_test:
        require(args.model is None, "--guard-test takes no model")
        native = flags = ["--guard-test"]
    else:
        require(args.model is not None and args.model.is_absolute(), "supply an absolute --model path")
        model = str(args.model)
        output = args.run or args.fidelity or args.visibility or args.adaptive
        if output:
            action = ("--adaptive" if args.adaptive else "--visibility" if args.visibility
                      else "--fidelity" if args.fidelity else "--run")
            if args.adaptive:
                require(profile == PILOT, "adaptive requires --variant 0.8b")
            if args.fidelity or args.visibility:
                require(profile == PILOT, "fidelity requires --variant 0.8b")
                if args._inside is None:
                    # Only the parent hashes the sealed observations. Neither
                    # their path nor their content enters the inference job.
                    with BASELINE.open("rb") as stream:
                        require(hashlib.file_digest(stream, "sha256").hexdigest() == BASELINE_SHA256,
                                "full-history evidence changed")
            out = output.absolute()
            require(out.parent.resolve(strict=True) == ROOT / "lab" and out.suffix == ".json" and
                    not os.path.lexists(out), "output must be a new JSON file directly under Neo's lab/")
            native = [action, model]
            flags = [action, str(out), "--model", model]
        else:
            native = ["--check", model]
            flags = ["--check", "--model", model]
        host_check(START)
    require(PROBE.is_file() and os.access(PROBE, os.X_OK), "build neo-qwen35-small first")
    if args._inside is None:
        unit = "neo-q35-" + uuid.uuid4().hex + ".service"
        job = subprocess.run(command(unit, flags, profile), cwd=ROOT, stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE)
        require(job.returncode == 0, f"guarded service exited with {job.returncode}")
        receipt = json.loads(job.stdout)
        require(receipt["guard"]["unit"] == unit and receipt["mode"] == native[0],
                "unexpected service response")
        require(receipt["guard"]["limits"] == profile.limits and receipt["result"]["variant"] == profile.variant,
                "unexpected model or resource profile")
        if args.run or args.fidelity or args.visibility or args.adaptive:
            publish(receipt, out)
        else:
            print(json.dumps(receipt))
        return 0
    group = verify_group(args._inside, profile)
    print(json.dumps(supervise(group, native, profile), allow_nan=False))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (RuntimeError, OSError, ValueError, KeyError, TypeError) as failure:
        print(f"qwen35-small stopped: {failure}", file=sys.stderr)
        sys.exit(1)
