"""Post-opening mechanical check. No challenge, model, NumPy or study scorer."""
from hashlib import sha256
from io import BytesIO
from itertools import permutations
import json
from pathlib import Path
from random import Random
import struct
import subprocess
import sys


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def run(exe):
    rng = Random(1638192)
    levels = (8, 32, 128, 512, 2048, 8192)
    base = rng.randbytes(16384)
    start = sha256(base).digest()
    cfg = struct.pack("<5I", 0x3833554e, 1, 1, levels[-1], 0)
    header = sha256(struct.pack("<8s4I32s2I", b"HOLO140", 1, 163, 0, len(cfg),
                                sha256(cfg).digest(), 17, 0) + cfg).digest()
    keys = [struct.pack("<16b", 2, 2, 2, *(1 - 2 * (a == i) for i in range(4)),
                        *([0] * 9)) for a in range(4)]
    # Deliberately omit time and source indices. Keep one cold address after write 1.
    limit = (1 << 25) - 1
    seen = set()
    slots = {}
    segments = []
    segment = bytearray()
    for i in range(levels[-1]):
        address = i if i < 4 else rng.randrange(1, 4)
        value = (limit, -limit, *(rng.randint(-limit, limit) for _ in range(30)))
        seen.add(value)
        slots[address] = value
        segment.extend(keys[address] + struct.pack("<32i", *value))
        if (i + 1) % 8 == 0:
            segment.extend(sha256(segment[-1152:]).digest())
        if i + 1 in levels:
            segments.append((bytes(segment), slots.copy()))
            segment.clear()
    require(len(seen) == levels[-1], "repeated input")

    commits = {}
    reads = 0
    for a, b in permutations(range(4), 2):
        wire = b"".join(s + keys[a] + keys[b] for s, _ in segments)
        proc = subprocess.run([exe], input=base + cfg + header + wire, timeout=30,
                              capture_output=True, check=True)
        result = BytesIO(proc.stdout)
        require(not proc.stderr and result.read(65) == b"R" + header + start, "init")
        for level, (_, table) in zip(levels, segments, strict=True):
            require(result.read(1) == b"H", "missing hash")
            before = result.read(32)
            require(commits.setdefault(level, before) == before, "query altered later state")
            require(result.read(1) == b"Y" and result.read(32) != before and
                    result.read(32) == before, "swap or undo")
            result.read(512)  # Ordinary controls have their own preregistered audit.
            raw, dual, swap = (struct.unpack("<64i", result.read(256)) for _ in range(3))
            # Integer Gram matrix has diagonal 16 and off-diagonal 12.
            expected = tuple(4 * t + 12 * sum(v[r] for v in table.values())
                             for addr in (a, b) for r, t in enumerate(table[addr]))
            require(raw == expected, "ordinary projection of corrected memory")
            require(dual == tuple(4 * t for t in table[a] + table[b]), "dual")
            require(swap == dual[32:] + dual[:32], "exchange")
            reads += 2
        require(result.read(289) == b"Z" + start + bytes(256), "restore")
        require(result.readline() == b"QEMU_JSON_BEGIN\n", "trailer")
        receipt = json.loads(result.readline())
        require(receipt["error"] == 0 and receipt["tape_restored_exact"] and
                receipt["checks"] == len(levels) and receipt["loans"] == 1 and
                result.read() == b"QEMU_JSON_END\n", "receipt")
    print(len(seen), "unique values,", reads, "exact ordered reads,",
          len(commits), "query-invariant checkpoints, final SHA-256", commits[8192].hex())


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve(strict=True))
