"""Fit the eight public input symbols only, with AGS Eigen Buddy and HoloLinear."""
import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qwen35_small import require

MODEL_SHA = "cedf89af31c9041b601fa58303285bc46d99c51baee1b13f5e919626ca526ee5"

IDS = (604, 710, 436, 380, 357, 417, 351, 414)  # space-prefixed JKLM and ABCD


def embedding_rows(path):
    """Parse this pinned GGUF v3 directory. Read only eight rows into memory."""
    with path.open("rb") as f:
        require(hashlib.file_digest(f, "sha256").hexdigest() == MODEL_SHA, "unexpected GGUF")
        f.seek(0)

        def number(fmt="Q"):
            return struct.unpack("<" + fmt, f.read(struct.calcsize("<" + fmt)))[0]

        def string():
            return f.read(number())

        def skip(kind, n=1):
            if kind == 8:
                for _ in range(n):
                    f.seek(number(), 1)
            elif kind == 9:
                for _ in range(n):
                    skip(number("I"), number())
            else:
                f.seek(n * (1, 1, 2, 2, 4, 4, 4, 1, 0, 0, 8, 8, 8)[kind], 1)

        require(f.read(4) == b"GGUF" and number("I") == 3, "expected GGUF v3")
        count, meta = number(), number()
        alignment = 32
        for _ in range(meta):
            name, kind = string(), number("I")
            if name == b"general.alignment":
                require(kind == 4, "bad alignment")
                alignment = number("I")
            else:
                skip(kind)
        offset = None
        for _ in range(count):
            name, shape = string(), tuple(number() for _ in range(number("I")))
            kind, start = number("I"), number()
            if name == b"token_embd.weight":
                require(shape == (1024, 248320) and kind == 30 and offset is None, "embedding geometry")
                offset = start
        require(offset is not None, "missing input embedding")
        base = (f.tell() + alignment - 1) // alignment * alignment + offset
        blocks = []
        for token in IDS:
            f.seek(base + token * 2048)
            blocks.append(f.read(2048))
    bits = np.frombuffer(b"".join(blocks), dtype="<u2").reshape(8, 1024)
    return (bits.astype("<u4") << 16).view("<f4").astype(np.float64)


def fit(lab, rows):
    sys.path.insert(0, str(lab.resolve()))
    from EIGEN_HOLO.eigen_buddy._lib.alignment.eigen_compress import EigenProjector, SpectrumConfig
    from EIGEN_HOLO.holo.weights.lib.holo_linear_spec import holo_linear_numpy

    config = SpectrumConfig.from_embeddings(rows)
    # Keep every centered direction and the mean. This is a precision experiment.
    config.geometric_dimension = 7
    fit = EigenProjector(config).fit(rows)
    u = np.column_stack((fit.projection_matrix, fit.mean))
    svh = np.column_stack((fit.project(rows), np.ones(8))).T
    restored = holo_linear_numpy(np.eye(8), u, svh)
    require(np.array_equal(restored.astype("<f4"), rows.astype("<f4")), "inexact factor round trip")
    return u, svh


def encode(u, svh):
    """Flat .U/.SVh convention in a data-only safetensors container."""
    header = {"__metadata__": {"labels": "JKLMABCD", "model": MODEL_SHA}}
    data = bytearray()
    for key, array in (("port.U", u), ("port.SVh", svh)):
        start = len(data)
        data.extend(np.asarray(array, dtype="<f8").tobytes())
        header[key] = {"dtype": "F64", "shape": list(array.shape), "data_offsets": [start, len(data)]}
    raw = json.dumps(header, separators=(",", ":")).encode()
    raw += b" " * (-len(raw) % 8)
    return struct.pack("<Q", len(raw)) + raw + data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab", type=Path)
    parser.add_argument("gguf", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    packet = encode(*fit(args.lab, embedding_rows(args.gguf)))
    with args.output.open("xb") as out:
        out.write(packet)
    require(args.output.read_bytes() == packet, "factor write failed")
    print(hashlib.sha256(packet).hexdigest(), len(packet), args.output)
