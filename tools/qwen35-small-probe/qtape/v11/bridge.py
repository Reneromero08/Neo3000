"""Adapt a reviewed Lab source in memory. Never write to the frontier tree."""
import hashlib
from pathlib import Path
import re
import runpy

FROZEN = runpy.run_path(str(Path(__file__).resolve().parents[1] / "import_v10.py"))
OP_NEO = 0x4E454F0B
# SHA-256 of sorted "<number> <name>\n" for the original 40 public opcodes.
WIRE_IDS = "0dd27adf8272d2670ede8960bd55232ec2c683fefafbdcd48f3cf4f2277f92a5"
DISPATCH = "static int dispatch_single_opcode("
PIPELINE = "static void run_op_holo_pipeline("
SEED = "    uint32_t s = hdr.tape_seed;"
ARGS = "tape, kill_tape, pay, pay_len, sha_before, initrd_sha, holo_sha, initrd_len, abc_sha"
CASE = re.compile(
    r"(?:else )?if \(opcode == (OP_[A-Z0-9_]+)\) \{\s*"
    r"(run_op_[a-zA-Z0-9_]+)\(" + re.escape(ARGS) + r"\);\s*\}\s*")
ROUTE = r"""
    if (hdr.opcode == NEO_OPCODE) {
        neo_main(mb_magic, mbi);
        return;
    }
    if (hdr.payload_bytes != pkt_len - 64U ||
        !can_dispatch(hdr.opcode, pkt + 64U, hdr.payload_bytes)) {
        serial_puts("QEMU_JSON_BEGIN\n{\"error\":\"route_refused\"}\nQEMU_JSON_END\n");
        outb(0xf4, 0x01);
        return;
    }
"""


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def inventory(src):
    for anchor in (DISPATCH, PIPELINE, SEED):
        check(src.count(anchor) == 1, "review changed AGS anchor " + anchor)
    start, end = src.index(DISPATCH), src.index(PIPELINE)
    check(start < end < src.index(SEED), "unexpected dispatcher order")
    segment = src[start:end]
    header, body = segment.split("{", 1)
    check(" ".join(header.split()) == (
        "static int dispatch_single_opcode( uint32_t opcode, volatile uint32_t *tape, "
        "volatile uint32_t *kill_tape, const uint8_t *pay, uint32_t pay_len, "
        "const uint8_t sha_before[32], const uint8_t initrd_sha[32], "
        "const uint8_t holo_sha[32], uint32_t initrd_len, const uint8_t abc_sha[32] )"),
        "review changed leaf ABI")
    definitions = re.findall(r"^#define\s+(OP_[A-Z0-9_]+)\s+([0-9]+)U\b", src, re.M)
    legacy = sorted((int(n), tag) for tag, n in definitions if int(n) <= 40)
    wire = "".join(f"{n} {tag}\n" for n, tag in legacy)
    check(hashlib.sha256(wire.encode()).hexdigest() == WIRE_IDS, "V10 wire ID drift")
    numbers = dict(definitions)
    check(len(numbers) == len(definitions) and numbers.pop("OP_HOLO_PIPELINE", None) == "18",
          "invalid AGS opcode definitions")
    table = {}
    names = set()
    body = body.strip()
    while match := CASE.match(body):
        tag, fn = match.groups()
        check(tag in numbers, "unbound opcode " + tag)
        index = int(numbers[tag])
        check(0 < index < 2**32 and index not in (18, OP_NEO) and index not in table,
              "duplicate or reserved ID")
        table[index] = fn
        names.add(tag)
        body = body[match.end():]
    check(" ".join(body.split()) == "else { return 0; } return 1; }" and names == numbers.keys(),
          "unrecognized AGS case or missing definition")
    check(set(range(1, 41)) - {18} <= table.keys(), "lost V10 operation")
    return table


def adapt(raw, pin, disable=(), added=(), replace=()):
    check(hashlib.sha256(raw).hexdigest() == pin, "review AGS source hash before building")
    src = raw.decode()
    table = inventory(src)
    declarations = []
    changed = set()
    for kind, group in (("disable", disable), ("add", added), ("replace", replace)):
        for i in group:
            check(0 < i < 2**32 and i not in (18, OP_NEO) and i not in changed,
                  "duplicate or reserved module")
            changed.add(i)
            check((i in table) == (kind != "add"), f"cannot {kind} opcode {i}")
            if kind == "disable":
                del table[i]
            else:
                table[i] = f"neo_leaf_{i}"
                declarations.append(f"extern ags_leaf {table[i]};")
    check(table, "no enabled leaf")
    rows = ", ".join("{%dU, %s}" % item for item in sorted(table.items()))
    registry = '\n'.join(['#include "ags_leaf.h"', *declarations,
                          '#define NEO_LEAVES ' + rows, '#include "ags_dispatch.h"', ''])
    linked = src[:src.index(DISPATCH)] + registry + src[src.index(PIPELINE):]
    return linked.replace(SEED, ROUTE + SEED).encode(), table
