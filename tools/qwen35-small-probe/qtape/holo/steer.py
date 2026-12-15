"""V13 post-score replay only. Route continuous actions, never vocabulary predictions."""
import hashlib
import json
import math
from pathlib import Path
import runpy
import struct
import sys

import numpy as np

GUEST = "f2edb91f0492406255ae522016ed0db496cfc09ee2f88d47150660b316787f4f"
COMPILER = "63d9140d2413fec9c839a9112292db94aa44ffba91c7581bab9b3761de81e927"
TAPE = "eb2c853099b16c65a7f7efcfcbe2ea40a4e2393510c59b7c0de8ce4fb4b1b7f2"
SOURCE = "e9fd2a6a17ac974563e8c5001d375e3122c4541abbaa411fac64dd369c96c2d8"
ID = "neo-holo-steer-20261215"
ROWS = (0, 8, 16, 24, 32, 40, 48, 56)


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def word(*v):
    return struct.pack("<%dI" % len(v), *v)


def digest(b):
    return hashlib.sha256(b).digest()


def witness(x, source, index):
    # OP 46 mode 1 sees a four-output application head. No vocabulary lookup.
    a, b = x
    need(all(math.isfinite(i) and abs(i) <= 10 for i in x), "action range")
    scores = [int(round(i * 100000)) for i in (a, b, -a, -b)]
    need(scores.count(max(scores)) == 1, "ambiguous sector")
    sector = scores.index(max(scores))
    tag = digest(b"NEO bearing actions v1" + bytes.fromhex(source) + word(index))
    body = struct.pack("<III4i32s", 0x57495434, 4, sector, *scores, tag)
    return word(0x4f503436, 1, 1, 0) + body + digest(body) + word(0), scores, sector


def graph(cc, registry, packet):
    node = cc["IrNodeSpec"]
    nop = cc["P44_NOP_BRANCH_OP"]

    def split(op, body, bit, left, right):
        return node(op, body, pred_kind="EQ", pred_slot=6, pred_shift=bit,
                    pred_mask=1, pred_val=1, next_true=right, next_false=left)
    nodes = [split(46, packet, 17, 1, 2), split(nop, b"", 16, 3, 4), split(nop, b"", 16, 5, 6)]
    nodes += [node(43, word(0, 0xabc04300 + k, 0)) if k % 2 == 0 else
              node(45, word(0, 0xabc04500 + k)) for k in range(4)]
    ir, meta = cc["compile_catalytic_ir"](nodes, registry, max_steps=4)
    need(digest(ir).hex() == meta["ir_sha256"], "compile")
    return ir, nodes


def run(api, rig, live):
    rig.guest = api["pinned"]("holo-v13", GUEST)
    cc = runpy.run_path(api["pinned"]("holo-cc13", COMPILER))
    (inv,), _ = rig.boot(42, b"", 13)
    registry = inv["modules"]
    need(len(registry) == 46 and any(q["op"] == 46 for q in registry), "V13 registry")
    if live:
        path = Path("runs/neo-holo-bearing-20261215.json")
        data = path.read_bytes()
        need(digest(data).hex() == SOURCE, "frozen actions")
        record = json.loads(data)
        pred = np.array(record["predictions"]["aligned"], dtype="<f8")
        need(pred.shape == (64, 2) and digest(pred.tobytes()).hex() ==
             record["receiver"]["aligned"]["actions"], "action digest")
        actions = [(i, pred[i]) for i in ROWS]
        source = SOURCE
    else:
        source = "00"*32
        actions = list(enumerate([[1,0], [0,1], [-1,0], [0,-1]]))
    rows = []
    controls = {}
    # A bad standalone witness must be rejected. Never route an unchecked
    # external payload through the stock router, which checks tape return.
    bad = bytearray(witness(actions[0][1], source, actions[0][0])[0])
    bad[76] ^= 1
    (error,), _ = rig.boot(46, bytes(bad), 13)
    need(not error["ok"] and not error["witness_verified"] and
         error["reason"] == "tampered_neo_witness_rejected", "tamper")
    for i, x in actions:
        packet, scores, k = witness(x, source, i)
        ir, nodes = graph(cc, registry, packet)
        if not controls:
            for j, leaf in enumerate(nodes[3:]):
                (direct,), _ = rig.boot(leaf.opcode, leaf.payload, 13)
                field = "semantic_sha256" if leaf.opcode == 43 else "det_result_sha256"
                controls[j] = (field, direct[field])
        (steer, branch, end), tag = rig.boot(44, ir, 13)
        field, answer = controls[k]
        need(steer["ok"] and steer["mode"] == 1 and steer["witness_verified"]
             and steer["top_token_id"] == steer["top_class"] == k and steer["vocab_rows"] == 4
             and steer["logits"] == scores and steer["tape_restored_exact"]
             and branch["tape_restored_exact"] and branch[field] == answer, "steering")
        need(end["initrd_sha256"] == tag and end["preflight_ok"] and
             end["executed_nodes"] == [0, 1+k//2, 3+k] and
             end["executed_opcodes"] == [46, cc["P44_NOP_BRANCH_OP"], nodes[3+k].opcode]
             and end["step_bus_snapshots"][0][6] == steer["bus_slot6"]
             and end["branch_decisions"] == [k//2, k%2, 1] and
             end["nodes_executed"] == end["nodes_restored"] == 3 and
             end["sha_tape_before"] == end["sha_tape_after"] == digest(rig.ir["tape"](13)).hex(),
             "control flow or loan")
        rows.append(dict(index=i, logits=scores, sector=k, packet=tag, nodes=end["executed_nodes"],
                         consumer=branch["opcode"], digest=answer, tape=end["sha_tape_after"],
                         trace=end["in_guest_ir_trace_sha256"]))
    return rows


if __name__ == "__main__":
    p = Path("bin")/("holo-tape-"+TAPE[:14])
    need(not p.is_symlink() and digest(p.read_bytes()).hex() == TAPE, "tape client")
    api = runpy.run_path(str(p))
    rig = api["Rig"]()
    need(sys.argv[1:] in (["public"], ["replay"]), "mode")
    if sys.argv[1] == "public":
        sectors = [r["sector"] for r in run(api, rig, False)]
        need(sectors == [0, 1, 2, 3], "sector control")
        print(sectors)
    else:
        path = Path("runs")/(ID+".json")
        claim = b"V13 steering started"
        rig.svc["durable_write"](path, claim)
        rows = run(api, rig, True)
        need(int((rig.cg/"memory.swap.peak").read_text()) == 0 and
             int(dict(line.split() for line in (rig.cg/"memory.events").read_text().splitlines())["oom"]) == 0,
             "memory")
        result = dict(id=ID, source=SOURCE, guest=GUEST, compiler=COMPILER, tamper_rejected=True,
                      peak=int((rig.cg/"memory.peak").read_text()), rows=rows)
        print(rig.svc["publish"](path, json.dumps(result, indent=2).encode()+b"\n", claim))
