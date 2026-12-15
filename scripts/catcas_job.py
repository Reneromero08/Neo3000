"""Single-use CatCAS Linux service entry point. No SSH or machine configuration."""
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import subprocess
import sys
import time
import uuid


EXPERIMENT = "neo-qwen35-08b-catcas-port-2026-12-14"
STARTUP = "neo-qwen35-08b-catcas-startup-2026-12-14"
ARMS = ("cold_native", "practice_projected", "cold_projected", "practice_native")
OUTPUT = Path("runs") / (EXPERIMENT + ".json")
MODEL = Path("models/Qwen3.5-0.8B-BF16.gguf")
MODEL_SHA = "cedf89af31c9041b601fa58303285bc46d99c51baee1b13f5e919626ca526ee5"


def require(test, message):
    if not test:
        raise RuntimeError(message)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def durable_write(path, data):
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def publish(path, data, claim=b""):
    """Replace only this attempt's exclusive claim, after a checked staged write."""
    digest = hashlib.sha256(data).hexdigest()
    stage = path.with_name("." + path.name + "." + uuid.uuid4().hex + ".pending")
    durable_write(stage, data)
    require(sha(stage) == digest, "staged result differs")
    if not claim:
        durable_write(path, b"")
    require(not path.is_symlink() and path.read_bytes() == claim, "attempt changed")
    os.replace(stage, path)
    directory = os.open(path.parent, os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    require(sha(path) == digest, "committed result differs")
    return digest


def service():
    group = Path("/proc/self/cgroup").read_text().strip()
    require(os.uname().nodename == "catcas" and os.geteuid() == os.getuid() == 1000
            and re.fullmatch(r"0::/system.slice/neo-catcas-[a-z0-9-]+\.service", group),
            "dedicated CatCAS service required")
    cg = Path("/sys/fs/cgroup" + group[3:])
    fields = ("memory.high", "memory.max", "memory.swap.max")
    for level in (cg, cg.parent):
        limits = {field: (level / field).read_text().strip() for field in fields}
        require(set(limits.values()) == {"max"}, "unexpected memory cap")
    require(resource.getrlimit(resource.RLIMIT_AS)[0] == resource.RLIM_INFINITY, "address cap")
    require(os.sched_getaffinity(0) == set(range(6)), "wrong CPU set")
    require(os.statvfs(".").f_bavail * os.statvfs(".").f_frsize > 64 << 20, "disk full")
    return cg, limits


def headroom():
    values = dict(line.split(":") for line in Path("/proc/meminfo").read_text().splitlines())
    return int(values["MemAvailable"].split()[0]) * 1024


def execute(manifest, study=EXPERIMENT):
    os.umask(0o077)
    cg, limits = service()
    require(study in (EXPERIMENT, STARTUP), "unknown study")
    output = OUTPUT.with_name(study + ".json")
    require(not output.exists() and not output.is_symlink(), "already attempted")
    if study == STARTUP:
        require(sha(OUTPUT) == "fd0b7d7af96d9064bd746fc95cb79faa3d64bd9ef86fec323149de0032a2fba1"
                and manifest["backend"] == "Vulkan+CPU", "unverified parent or device")
    require(set(manifest) == {"commit", "files", "backend"}
            and re.fullmatch("[a-f0-9]{40}", manifest["commit"]), "bad manifest")
    gpu = manifest["backend"] == "Vulkan+CPU"
    require(gpu or manifest["backend"] == "CPU", "unknown backend")
    paths = manifest["files"]
    names = {"worker", "port", "qemu", "factors"}
    require(paths.keys() == (names | {"icd", "driver", "display"} if gpu else names), "bad inputs")
    for item in paths.values():
        path = Path(item["path"])
        require(path.parent == Path("bin") and not path.is_symlink() and path.is_file()
                and sha(path) == item["sha256"], "deployment mismatch")
    if gpu:
        require(Path(os.environ["VK_DRIVER_FILES"]).resolve() == Path(paths["icd"]["path"]).resolve()
                and os.environ["LD_LIBRARY_PATH"] == str(Path("bin").resolve()), "wrong driver path")
    worker, port, qemu, factors = (paths[k]["path"] for k in ("worker", "port", "qemu", "factors"))
    subprocess.run([qemu, port, "--self-test"], check=True, timeout=60)
    subprocess.run([worker, "--self-test"], check=True, timeout=60)
    subprocess.run([worker, "--port-test", qemu, port, factors], check=True, timeout=60)
    device = json.loads(subprocess.check_output([worker, "--device"], timeout=240))
    require(device["backend"] == manifest["backend"] and device["bf16_test"] == "passed", "BF16 preflight")
    require(not MODEL.is_symlink() and MODEL.stat().st_size == 1516744736
            and sha(MODEL) == MODEL_SHA, "GGUF misbound")
    require(headroom() > 6 << 30, "low initial headroom")
    claim = (json.dumps({"attempt": study, "nonce": uuid.uuid4().hex}) + "\n").encode()
    durable_write(output, claim)
    receipt = {"id": study, "deployment": manifest, "preflight": device}
    args = [str(MODEL), qemu, port, factors]
    if study == STARTUP:
        receipt["arms"] = {}
        for arm in ARMS:
            print("starting", arm, flush=True)
            trial = observe([worker, "--startup", *args, arm], cg, limits)
            receipt["arms"][arm] = trial
            if trial["returncode"]:
                break
    else:
        trial = observe([worker, "--catcas", *args], cg, limits)
        receipt.update(trial)
    encoded = (json.dumps(receipt, indent=2, allow_nan=False) + "\n").encode()
    print("sealed", publish(output, encoded, claim), flush=True)
    require(trial["returncode"] == 0, "worker failed")


def observe(command, cg, limits):
    before = headroom()
    require(before > 6 << 30, "low initial headroom")
    started = time.monotonic()
    minimum = before
    pinned = set()
    with subprocess.Popen(command, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL) as child:
        try:
            while True:
                try:
                    data, _ = child.communicate(timeout=0.5)
                    break
                except subprocess.TimeoutExpired:
                    minimum = min(minimum, headroom())
                    for task in Path(f"/proc/{child.pid}/task").glob("*"):
                        try:
                            cpus = os.sched_getaffinity(int(task.name))
                        except ProcessLookupError:
                            continue
                        if len(cpus) == 1:
                            pinned.update(cpus)
                    # No job memory ceiling. Stop our process only on system distress.
                    require(minimum > 2 << 30, "system RAM reserve exhausted")
                    require(time.monotonic() - started < 3600, "run timed out")
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
    elapsed = time.monotonic() - started
    events = {key: int(value) for key, value in
              (line.split() for line in (cg / "memory.events").read_text().splitlines())}
    guard = {"limits": limits, "events": events, "elapsed_seconds": elapsed,
             "min_available_bytes": minimum, "initial_available_bytes": before,
             "peak_bytes": int((cg / "memory.peak").read_text()),
             "swap_peak_bytes": int((cg / "memory.swap.peak").read_text()),
             "child_peak_rss_bytes": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss * 1024,
             "cpu_set": sorted(os.sched_getaffinity(0)), "pinned_cpus_seen": sorted(pinned)}
    return {"guard": guard, "returncode": child.returncode, "result": json.loads(data) if data else None}


if __name__ == "__main__":
    require(len(sys.argv) in (2, 3), "manifest and optional study required")
    execute(json.loads(sys.argv[1]), *sys.argv[2:])
