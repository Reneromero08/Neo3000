#!/usr/bin/env python3
"""Offline read-only OP195 CatCAS parity auditor."""
import ast
import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np

STAGE = "OP195"
MODE = "qualify"
ARM = "live"
OPCODE = 195
GUEST = "c4076b4d795d5b604a9f93651925e8410fb57374f7cbd008cf2dbd304cf55df2"
NATIVE = "22cd74aa1dd95d5bfba78bf91d8b301ed7c6de42650e3e594754b239729d8d64"
OLD_GUEST = "fc261cbea3c9aacd9fe809291610173cbebb887a8c225c9fa2b6af1e42e04d56"
OLD_SCALAR = "ee2f5f568686afb71f70ecfa7acdd14a008d255378677727c1ac4235144c050d"
WEIGHTS = "b08fe5f7dc82800eae7bab552b6975c2da3cf4ceb1be9d7df1c6b0850bad6bcd"
MODEL = "cedf89af31c9041b601fa58303285bc46d99c51baee1b13f5e919626ca526ee5"
RUNTIME = "4f9a34547ba56966eb80b1649f5a653d4ec4409b66aed37ba7e6d263843961fb"

MANIFEST_KEYS = {"stage", "mode", "arm", "controller", "binaries", "sources"}
REQUIRED_SOURCES = (
    "TASKS.md",
    "scripts/neo_mission.py",
    "lab/MISSION.md",
    "lab/neo-loop-189-live.json",
)
SEAL_KEYS = ("bank", "banks", "bank_seals", "seals", "seal", "bank_seal")
HEX = frozenset("0123456789abcdefABCDEF")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def h64(value):
    return isinstance(value, str) and len(value) == 64 and all(c in HEX for c in value)


def zero(value):
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return value == 0
    if isinstance(value, str):
        return value.strip() == "0"
    return False


class Audit:
    def __init__(self):
        self.errors = []
        self.count = 0

    def ok(self, condition, message):
        self.count += 1
        if not condition:
            self.errors.append(message)
        return bool(condition)


def load_json(path, label, audit):
    try:
        raw = Path(path).read_bytes()
    except OSError as exc:
        audit.ok(False, f"{label}: read failed: {exc}")
        return None, None
    try:
        obj = json.loads(raw)
    except Exception as exc:
        audit.ok(False, f"{label}: invalid json: {exc}")
        return None, raw
    return obj, raw


def source_path(rel, manifest_path):
    path = Path(rel)
    if path.is_absolute():
        return path if path.is_file() else None
    manifest = Path(manifest_path).resolve()
    for base in (Path.cwd(), manifest.parent.parent, manifest.parent):
        candidate = base / path
        if candidate.is_file():
            return candidate
    return None


def owner(seed):
    data = bytearray()
    for _ in range(4096):
        seed = (1664525 * seed + 1013904223) & 0xFFFFFFFF
        data.extend(struct.pack("<I", seed))
    return bytes(data)


def packet_parts(opcode):
    seed = 18901
    pad = hashlib.shake_256(struct.pack("<I", seed)).digest(3584 * 4)
    raw = owner(seed)
    dirty = bytes(x ^ y for x, y in zip(raw, pad)) + raw[len(pad):]
    initial = (np.random.default_rng(18903).standard_normal(1024) / 64).astype("<f4").tobytes()
    body = struct.pack("<II", opcode, 0) + initial + pad + bytes.fromhex(WEIGHTS)
    request = (
        struct.pack(
            "<8s4I32s2I",
            b"HOLO140",
            1,
            opcode,
            0,
            len(body),
            bytes.fromhex(sha(body)),
            seed,
            0,
        )
        + body
    )
    return request, sha(request), sha(raw), sha(dirty)


def const_node(tree, name):
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == name:
                    return node.value
        elif isinstance(node, ast.AnnAssign):
            if isinstance(node.target, ast.Name) and node.target.id == name:
                return node.value
    return None


def const_value(node):
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "dict"
        and not node.args
    ):
        result = {}
        for kw in node.keywords:
            if kw.arg is None:
                return None
            result[kw.arg] = ast.literal_eval(kw.value)
        return result
    return ast.literal_eval(node)


def controller_info(path, audit):
    try:
        source = path.read_bytes()
    except OSError as exc:
        audit.ok(False, f"controller: read failed: {exc}")
        return {"sha": None, "pins": None, "weights": None, "model": None, "runtime": None}
    info = {"sha": sha(source), "pins": None, "weights": None, "model": None, "runtime": None}
    try:
        tree = ast.parse(source.decode("utf-8"))
    except Exception as exc:
        audit.ok(False, f"controller: parse failed: {exc}")
        return info

    for name in ("PINS", "WEIGHTS", "MODEL", "RUNTIME"):
        node = const_node(tree, name)
        if node is None:
            continue
        try:
            value = const_value(node)
        except Exception:
            audit.ok(False, f"controller: {name} not literal")
            continue
        info[name.lower()] = value
    return info


def norm_trace(value, label, audit):
    if not isinstance(value, list):
        audit.ok(False, f"{label}: not a list")
        return None
    audit.ok(len(value) == 50, f"{label}: expected 50 trace hashes")
    result = []
    for index, item in enumerate(value):
        if not h64(item):
            audit.ok(False, f"{label}[{index}]: not sha256")
            result.append(None)
        else:
            result.append(item.lower())
    return result


def final_bytes(value, label, audit):
    if not isinstance(value, str):
        audit.ok(False, f"{label}: not a hex string")
        return None
    try:
        result = bytes.fromhex(value)
    except ValueError:
        audit.ok(False, f"{label}: invalid hex")
        return None
    audit.ok(len(result) == 4096, f"{label}: expected 4096 bytes")
    return result


def check_wire(r, expected_receipt):
    import hashlib
    import json

    def require(ok, message):
        if not ok:
            raise ValueError(message)

    try:
        v, a = r["vm"], r["accounting"]
        require(
            a["boots"] == 2
            and a["swap"] == 0
            and a["oom"] == 0
            and a["peak"] < a["high_bytes"] == (6 << 30)
            and a["max_bytes"] == (8 << 30)
            and int(a["memory_events"]["high"]) == 0,
            "resource bounds",
        )
        require(v["exit"] == 1, "exit")
        h, trace = v["header"], v["trace"]
        end = bytes.fromhex(v["final"])
        receipt = expected_receipt
        wire = (
            b"Q"
            + b"".join(bytes.fromhex(s) for s in h + trace)
            + end
            + b"QEMU_JSON_BEGIN\n"
            + json.dumps(receipt, separators=(",", ":")).encode()
            + b"\nQEMU_JSON_END\n"
        )
        require(
            v["wire_bytes"] == len(wire)
            and v["wire_sha"] == hashlib.sha256(wire).hexdigest(),
            "serial transcript",
        )
    except ValueError:
        raise
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError("malformed record") from exc
    return True


def check_vm(record, label, audit, req_sha, base_sha, padded_sha):
    vm = record.get("vm") if isinstance(record, dict) else None
    if not isinstance(vm, dict):
        audit.ok(False, f"{label}.vm missing or not object")
        return None

    header = vm.get("header")
    header_norm = None
    if not isinstance(header, list):
        audit.ok(False, f"{label}.vm.header not a list")
    else:
        audit.ok(len(header) >= 4, f"{label}.vm.header too short")
        header_norm = [x.lower() if isinstance(x, str) else x for x in header]
        for index, item in enumerate(header_norm):
            audit.ok(h64(item), f"{label}.vm.header[{index}] not sha256")
        audit.ok(
            header_norm[:4] == [req_sha, WEIGHTS, padded_sha, padded_sha],
            f"{label}.vm.header pins mismatch",
        )

    trace = norm_trace(vm.get("trace"), f"{label}.vm.trace", audit)
    final = final_bytes(vm.get("final"), f"{label}.vm.final", audit)
    if isinstance(trace, list) and trace and final is not None:
        audit.ok(sha(final) == trace[-1], f"{label}.vm.final != last trace hash")

    expected_receipt = {
        "opcode": 195 if label == "OP195" else 189,
        "before": base_sha,
        "after": base_sha,
        "error": 0,
    }
    audit.ok(vm.get("receipt") == expected_receipt, f"{label}.vm.receipt mismatch")

    check_wire(record, expected_receipt)
    if "wire_sha" in vm:
        audit.ok(h64(vm.get("wire_sha")), f"{label}.vm.wire_sha not sha256")
    if "wire_bytes" in vm:
        wire_bytes = vm.get("wire_bytes")
        audit.ok(
            isinstance(wire_bytes, int)
            and not isinstance(wire_bytes, bool)
            and wire_bytes > 5921,
            f"{label}.vm.wire_bytes invalid",
        )
    return {
        "header": header_norm,
        "trace": trace,
        "final": final,
        "receipt": vm.get("receipt"),
    }


def check_reference(record, label, audit):
    if not isinstance(record, dict):
        audit.ok(False, f"{label}: missing record")
        return None
    trace = norm_trace(record.get("reference"), f"{label}.reference", audit)
    final = final_bytes(record.get("reference_final"), f"{label}.reference_final", audit)
    if isinstance(trace, list) and trace and final is not None:
        audit.ok(
            sha(final) == trace[-1],
            f"{label}.reference_final != last reference hash",
        )
    return {"trace": trace, "final": final}


def check_accounting(accounting, label, audit):
    if not isinstance(accounting, dict):
        audit.ok(False, f"{label}.accounting missing or not object")
        return None

    audit.ok(zero(accounting.get("swap")), f"{label}.accounting.swap nonzero")
    audit.ok(zero(accounting.get("oom")), f"{label}.accounting.oom nonzero")

    events = accounting.get("memory_events")
    if not isinstance(events, dict):
        audit.ok(False, f"{label}.accounting.memory_events missing")
    else:
        for key in ("high", "low", "max", "oom", "oom_kill", "oom_group_kill"):
            audit.ok(
                zero(events.get(key)),
                f"{label}.accounting.memory_events.{key} nonzero",
            )

    for key in (
        "boots",
        "elapsed",
        "high_bytes",
        "max_bytes",
        "minimum_available",
        "peak",
    ):
        audit.ok(key in accounting, f"{label}.accounting.{key} missing")

    return {
        "swap": accounting.get("swap"),
        "oom": accounting.get("oom"),
        "memory_events": events if isinstance(events, dict) else None,
    }


def seal_fields(record):
    found = {}
    if not isinstance(record, dict):
        return found
    vm = record.get("vm")
    scopes = [("", record), ("vm.", vm if isinstance(vm, dict) else {})]
    for prefix, scope in scopes:
        for key in SEAL_KEYS:
            if key in scope:
                found[prefix + key] = scope[key]
    return found


def run(argv):
    audit = Audit()
    new_path, old_path = argv[0], argv[1]
    manifest_path = Path(argv[2]) if len(argv) == 3 else Path("lab/mission.json")

    new, _new_raw = load_json(new_path, "OP195", audit)
    old, old_raw = load_json(old_path, "OP189", audit)
    mission, manifest_raw = load_json(manifest_path, "manifest", audit)
    manifest_sha = sha(manifest_raw) if manifest_raw is not None else None

    controller = None

    if isinstance(mission, dict):
        audit.ok(set(mission) == MANIFEST_KEYS, "manifest keys not exact")
        audit.ok(mission.get("stage") == STAGE, "manifest stage mismatch")
        audit.ok(mission.get("mode") == MODE, "manifest mode mismatch")
        audit.ok(mission.get("arm") == ARM, "manifest arm mismatch")

        controller = mission.get("controller")
        audit.ok(h64(controller), "manifest controller not sha256")
        audit.ok(
            mission.get("binaries") == {"guest": GUEST, "native": NATIVE},
            "manifest binaries mismatch",
        )

        sources = mission.get("sources")
        audit.ok(isinstance(sources, dict) and bool(sources), "manifest sources invalid")
        if isinstance(sources, dict):
            for rel in REQUIRED_SOURCES:
                audit.ok(h64(sources.get(rel)), f"manifest source pin missing: {rel}")

            live_keys = [key for key in sources if Path(key).name == "live.py"]
            audit.ok(len(live_keys) == 1, "manifest live.py source count != 1")
            if len(live_keys) == 1:
                live_key = live_keys[0]
                audit.ok(
                    sources.get(live_key) == controller,
                    "manifest controller != live.py source pin",
                )
                live_path = source_path(live_key, manifest_path)
                audit.ok(live_path is not None, "controller source file missing")
                if live_path is not None:
                    info = controller_info(live_path, audit)
                    audit.ok(info["sha"] == controller, "controller source hash mismatch")
                    pins = info["pins"]
                    audit.ok(
                        isinstance(pins, dict)
                        and pins.get("guest") == GUEST
                        and pins.get("native") == NATIVE,
                        "controller PINS guest/native mismatch",
                    )
                    audit.ok(info["weights"] == WEIGHTS, "controller WEIGHTS pin mismatch")
                    if info["model"] is not None:
                        audit.ok(info["model"] == MODEL, "controller MODEL pin mismatch")
                    if info["runtime"] is not None:
                        audit.ok(info["runtime"] == RUNTIME, "controller RUNTIME pin mismatch")

            for rel, digest in sources.items():
                audit.ok(h64(digest), f"source hash format invalid: {rel}")
                path = source_path(rel, manifest_path)
                if path is None:
                    audit.ok(False, f"source file missing: {rel}")
                elif h64(digest):
                    audit.ok(sha(path.read_bytes()) == digest, f"source drifted: {rel}")

            if old_raw is not None:
                audit.ok(
                    sources.get("lab/neo-loop-189-live.json") == sha(old_raw),
                    "OP189 argument != manifest source pin",
                )

    if isinstance(new, dict):
        audit.ok(new.get("mode") == MODE, "OP195 mode mismatch")
        audit.ok(new.get("arm") == ARM, "OP195 arm mismatch")
        if "stage" in new:
            audit.ok(new.get("stage") == STAGE, "OP195 stage mismatch")
        audit.ok(controller is not None and new.get("controller") == controller, "OP195 controller mismatch")
        audit.ok(
            new.get("binaries") == {"guest": GUEST, "native": NATIVE},
            "OP195 binaries mismatch",
        )
        audit.ok(
            manifest_sha is not None
            and new.get("contract", new.get("manifest")) == manifest_sha,
            "OP195 contract != raw manifest sha256",
        )
        if "model" in new:
            audit.ok(new.get("model") == MODEL, "OP195 model mismatch")
        if "runtime" in new:
            audit.ok(new.get("runtime") == RUNTIME, "OP195 runtime mismatch")

    if isinstance(old, dict):
        audit.ok(old.get("mode") == MODE, "OP189 mode mismatch")
        audit.ok(old.get("arm") == ARM, "OP189 arm mismatch")
        old_bins = old.get("binaries")
        if isinstance(old_bins, dict):
            audit.ok(old_bins.get("guest") == OLD_GUEST, "OP189 guest pin mismatch")
            audit.ok(old_bins.get("native") == NATIVE, "OP189 native pin mismatch")
            if "scalar" in old_bins:
                audit.ok(old_bins.get("scalar") == OLD_SCALAR, "OP189 scalar pin mismatch")
        if "model" in old:
            audit.ok(old.get("model") == MODEL, "OP189 model mismatch")
        if "runtime" in old:
            audit.ok(old.get("runtime") == RUNTIME, "OP189 runtime mismatch")

    _request, req_sha, base_sha, padded_sha = packet_parts(195)
    _old_request, old_req_sha, old_base_sha, old_padded_sha = packet_parts(189)

    new_vm = check_vm(new, "OP195", audit, req_sha, base_sha, padded_sha)
    old_vm = check_vm(old, "OP189", audit, old_req_sha, old_base_sha, old_padded_sha)
    new_ref = check_reference(new, "OP195", audit)
    old_ref = check_reference(old, "OP189", audit)

    if (
        new_vm
        and old_vm
        and isinstance(new_vm.get("header"), list)
        and isinstance(old_vm.get("header"), list)
    ):
        audit.ok(
            len(new_vm["header"]) == len(old_vm["header"]),
            "header length differs from OP189",
        )
        audit.ok(
            new_vm["header"][4:] == old_vm["header"][4:],
            "corresponding header bank seals differ from OP189",
        )

    old_guest_trace = old_vm.get("trace") if old_vm else None
    old_ref_trace = old_ref.get("trace") if old_ref else None
    if isinstance(old_guest_trace, list) and isinstance(old_ref_trace, list):
        audit.ok(old_guest_trace == old_ref_trace, "OP189 guest trace != OP189 reference trace")

    comparisons_trace = (
        ("OP195 guest", new_vm.get("trace") if new_vm else None),
        ("OP195 native", new_ref.get("trace") if new_ref else None),
        ("OP189 native", old_ref_trace),
    )
    if isinstance(old_guest_trace, list):
        for label, trace in comparisons_trace:
            if trace is not None:
                audit.ok(trace == old_guest_trace, f"{label} trace != OP189 guest trace")
    else:
        audit.ok(False, "OP189 guest trace unavailable")

    old_guest_final = old_vm.get("final") if old_vm else None
    old_ref_final = old_ref.get("final") if old_ref else None
    if old_guest_final is not None and old_ref_final is not None:
        audit.ok(old_guest_final == old_ref_final, "OP189 guest final != OP189 reference final")

    comparisons_final = (
        ("OP195 guest", new_vm.get("final") if new_vm else None),
        ("OP195 native", new_ref.get("final") if new_ref else None),
        ("OP189 native", old_ref_final),
    )
    if old_guest_final is not None:
        for label, final in comparisons_final:
            if final is not None:
                audit.ok(final == old_guest_final, f"{label} final != OP189 guest final")
    else:
        audit.ok(False, "OP189 guest final unavailable")

    new_seals = seal_fields(new)
    old_seals = seal_fields(old)
    if new_seals or old_seals:
        audit.ok(new_seals == old_seals, "bank seal fields differ from OP189")

    new_accounting = check_accounting(
        new.get("accounting") if isinstance(new, dict) else None,
        "OP195",
        audit,
    )
    if isinstance(old, dict) and "accounting" in old:
        check_accounting(old.get("accounting"), "OP189", audit)

    new_header = new_vm.get("header") if new_vm else None
    new_trace = new_vm.get("trace") if new_vm else None
    new_final = new_vm.get("final") if new_vm else None

    return {
        "ok": not audit.errors,
        "checks": audit.count,
        "errors": audit.errors,
        "manifest_sha256": manifest_sha,
        "controller": controller,
        "binaries": new.get("binaries") if isinstance(new, dict) else None,
        "mode": MODE,
        "arm": ARM,
        "opcode": OPCODE,
        "packet_sha256": req_sha,
        "owner_base_sha256": base_sha,
        "padded_sha256": padded_sha,
        "trace_hashes": len(new_trace) if isinstance(new_trace, list) else None,
        "final_sha256": sha(new_final) if new_final is not None else None,
        "bank_seals": (
            len(new_header) - 4
            if isinstance(new_header, list) and len(new_header) >= 4
            else None
        ),
        "accounting": new_accounting,
    }


def main():
    if len(sys.argv) not in (3, 4):
        report = {
            "ok": False,
            "checks": 0,
            "errors": ["usage: audit195.py OP195.json lab/neo-loop-189-live.json [mission.json]"],
        }
    else:
        try:
            report = run(sys.argv[1:])
        except Exception as exc:
            report = {
                "ok": False,
                "checks": 0,
                "errors": [f"audit exception: {type(exc).__name__}: {exc}"],
            }
    print(json.dumps(report, separators=(",", ":"), sort_keys=True))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
