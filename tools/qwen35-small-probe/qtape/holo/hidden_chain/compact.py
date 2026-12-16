"""Compile a shuffled continuous binding stream into a single compact blob."""
import struct

import numpy as np

from fixture import require


def pack(values, width):
    bits = 0
    for slot, v in enumerate(values):
        require(0 <= int(v) < 1 << width, 'field overflow')
        bits |= int(v) << (slot*width)
    return bits.to_bytes((len(values)*width + 7)//8, 'little')


def compile_table(rows, *, fused, quantized):
    # No paths, row labels, future cues or external dictionary supplied.
    by_key = {k.tobytes(): v.tobytes() for k, v in rows}
    require(len(by_key) == len(rows) and set(by_key.values()) <= by_key.keys(), 'graph')
    table = {k: by_key[v] for k, v in by_key.items()} if fused else by_key
    targets = sorted(set(table.values()))
    rest = sorted(by_key.keys() - set(targets))
    n, m = len(rows), len(targets)
    bits = (m - 1).bit_length()
    code = {key: i for i, key in enumerate(targets)}
    # Exact outputs double as the first m matching keys. The other
    # centers need only resolve the noisy start. No external pool.
    tail = b''.join(rest)
    if quantized:
        tail = pack(np.rint(np.frombuffer(tail, dtype='<f8') * 50) + 31, 6)
    links = pack([code[table[key]] for key in targets + rest], bits)
    return struct.pack('<5B', n, m, bits, fused, quantized) + b''.join(targets) + tail + links
