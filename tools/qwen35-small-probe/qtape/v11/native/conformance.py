"""CatCAS engineering fixtures for the native registry. Public inputs only."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import struct
import sys

PROJECT = 0x4e454f0c
REFUSAL = b'QEMU_JSON_BEGIN\n{"error":"neo_route_refused"}\nQEMU_JSON_END\n'
HOST = {
    "runner": "442cecf00972cbcda502b1cc6176d605cfbb701ad13a3a86bef9336f91f3c0b8",
    "transport": "c55329c213d3546296a64114595ab7f6e93e2e59b020ad3d644c6ac1f84f6d00",
    "service": "587c0a24e7d18eecd18d1196687184e8cd71165e8f189a109914f550c73ce37c",
    "full": "8af85c694ed9d9fa33639b13d63d4d1a8f65f0ad31216e90a6becaf39aa500bf",
}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def vectors():
    hidden = struct.pack("<1024f", *[(i % 19 - 7) / 16 for i in range(1024)])
    weights = b"".join(struct.pack("<f", (i % 31 - 12) / 8)[2:] for i in range(4096))
    return hidden, weights


def reference(v, inputs=None):
    sums = v["direct"](*(inputs or vectors()))
    return sha(b"".join(x.to_bytes(72, "little", signed=True) for x in sums))


def validate(files):
    need(set(files) == set(HOST) | {"control", "joint", "rows", "fault"}, "inventory")
    paths = {}
    for key, (name, digest) in files.items():
        p = Path(name)
        need(p.parent == Path("bin") and not p.is_symlink() and p.is_file() and
             sha(p.read_bytes()) == digest == HOST.get(key, digest), key)
        paths[key] = name
    svc = runpy.run_path(paths["service"])
    svc["service"]()
    need(os.getpriority(os.PRIO_PROCESS, 0) >= 10 and svc["headroom"]() > 6 << 30, "guard")
    v = runpy.run_path(paths["transport"])
    for file, digest in v["BIND"].items():
        need(not file.is_symlink() and sha(file.read_bytes()) == digest, "firmware")
    return paths, v, runpy.run_path(paths["runner"])


def run(files):
    paths, v, r = validate(files)
    logs = {}

    def probe(test, key, packet):
        p = r["probe"](v, paths[key], packet)
        logs[test] = dict(image=key, input=sha(packet), output=sha(p.stdout), code=p.returncode)
        return p

    def success(name, key, packet):
        decoded = r["decoded"](probe(name, key, packet))
        need(decoded and all(d["tape_restored_exact"] for d in decoded), "return " + name)
        return decoded

    frame, pipeline = r["frame"], r["pipeline"]
    one = (1, struct.pack("<5I", 1, 1, 0x7fffffff, 0xffffffff, 0x7fffffff))
    two = (2, struct.pack("<4I", 1, 0, 0xfffffffe, 0x1ffff))
    stock = pipeline(one, two)
    old = success("v10", "full", stock)
    draft = success("v11", "control", stock)
    joint = success("compatible", "joint", stock)
    chain = old[-1]["in_guest_chain_sha256"]
    need(joint[:2] == old[:2] and joint[-1]["in_guest_chain_sha256"] == chain and
         joint[-1]["stages_restored"] == 2, "V10 compatibility")
    if draft[-1]["preflight_ok"]:
        need(draft[:2] == old[:2] and draft[-1]["in_guest_chain_sha256"] == chain, "stock V11")
    else:
        need(len(draft) == 1 and draft[0]["preflight_reason"] == "short_pipeline_header"
             and draft[0]["stages_ok"] == 0, "unrecognized upstream failure")

    info = frame(42, b"", bytes(32), 7)
    before, = success("inventory_before", "control", info)
    after, = success("inventory_after", "joint", info)
    inventory = {d["op"]: d for d in after["modules"]}
    need(after["abi_version"] == 11 and len(inventory) == after["n_registered_modules"]
         and set(inventory) == set(range(1, 43)) - {18} | {PROJECT} and
         before["modules"] == [d for d in after["modules"] if d["op"] != PROJECT],
         "module identity")
    need(inventory[PROJECT] == dict(op=PROJECT, name="NEO_EXACT_PROJECT",
         lo=0, hi=1151, sc=1152, br=0, bw=0, cp=0), "register contract")
    hidden, weights = vectors()
    expect = reference(v)

    def leaf(head, layout=0, x=hidden):
        w = weights
        if layout:
            w = b"".join(v["rotate"](weights[i:i+2048]) for i in range(0, len(w), 2048))
        return PROJECT, struct.pack("<3I", 11, head, layout) + x + w

    observations = []
    for layout in (0, 1):
        pair = pipeline(one, leaf(200, layout), leaf(201, layout), two)
        a, x, y, b, bus = success("layout_" + str(layout), "joint", pair)
        need([a["opcode"], x["head"], y["head"], b["opcode"]] == [1, 200, 201, 2] and
             a["h5_errs"] == a["h6_errs"] == b["and49_errs"] == 0 and
             bus["preflight_ok"] and bus["stages_restored"] == bus["stages_ok"] == 4 and
             bus["stage_opcodes"] == [1, PROJECT, PROJECT, 2] and
             x["input_tape"] == y["input_tape"] == bus["sha_tape_before"] == bus["sha_tape_after"]
             and len({x["input_tape"], x["mid"], y["mid"]}) == 3
             and x["exact"] == y["exact"] == expect, "composed projection")
        observations.append(dict(layout=layout, tape=x["input_tape"], writes=[x["mid"], y["mid"]],
                                 chain=bus["in_guest_chain_sha256"], returned=bus["stages_restored"]))
    # AGS chains the restored work prefix and the bus. Hold both fixed
    # while changing one input, so output equality must be judged separately.
    other = struct.pack("<f", 1.0) + hidden[4:]
    changed = pipeline(one, leaf(200, x=other), leaf(201, x=other), two)
    _, x, y, _, bus = success("different_input", "joint", changed)
    need(x["exact"] == y["exact"] == reference(v, (other, weights)) != expect
         and bus["stages_restored"] == 4, "input intervention")
    mutation = dict(expected=x["exact"], chain=bus["in_guest_chain_sha256"])
    direct, = success("single", "joint", frame(*leaf(201), bytes(32), 1234))
    need(direct["exact"] == expect and direct["input_tape"] != observations[0]["tape"], "new seed")
    reduced, = success("pruned", "rows", frame(*leaf(200), bytes(32), 1234))
    need(reduced["exact"] == expect and reduced["head"] == 200, "reduced pair")
    corrupt = bytearray(leaf(200)[1])
    struct.pack_into("<I", corrupt, 12, 0x7f800000)
    length = bytearray(stock)
    struct.pack_into("<I", length, 64 + 4 + 8 + len(one[1]) + 4, 0xffffffff)
    bad = {
        "late_missing": pipeline(one, leaf(202)),
        "late_wrong_role": pipeline(one, leaf(100)),
        "late_short": pipeline(one, (PROJECT, b"")),
        "late_nonfinite": pipeline(one, (PROJECT, corrupt)),
        "late_length": length,
        "late_nested": pipeline(one, (18, b"")),
        "trailing": stock + b"x",
        "missing_capsule": pipeline(one, (41, b"")),
        "single_bad_input": frame(PROJECT, corrupt, bytes(32)),
        "test_leaf_absent": pipeline(one, (401, b"")),
        "unlinked": pipeline(one, leaf(201)),
    }
    for name, packet in bad.items():
        p = probe(name, "rows" if name == "unlinked" else "joint", packet)
        need(p.returncode == 3 and p.stdout == REFUSAL, "partial execution " + name)
    fault = probe("dirty", "fault", pipeline((401, b""), one))
    need(fault.returncode == 3 and fault.stdout ==
         b'STAGE_JSON_BEGIN\n{"dirty_test":true}\nSTAGE_JSON_END\n' + REFUSAL, "failed return")
    return dict(files=files, registry=inventory[PROJECT], count=len(inventory), legacy_chain=chain,
                upstream=draft[-1].get("preflight_reason", "ok"), expected=expect,
                observations=observations, mutation=mutation, rejected=list(bad),
                stopped_on_dirty=True, logs=logs)


if __name__ == "__main__":
    print(json.dumps(run(json.loads(sys.argv[1])), indent=2))
