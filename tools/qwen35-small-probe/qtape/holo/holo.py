"""NEO lossless indexed HOLO v1. A byte container, never a PyTorch pickle."""
import argparse
import ctypes as c
import hashlib
import json
import os
from pathlib import Path
import resource
import struct
import time

import numpy as np

PILOT = "cedf89af31c9041b601fa58303285bc46d99c51baee1b13f5e919626ca526ee5"
SIZE = 1516744736
BLOCK = 1 << 20
HEADER = struct.Struct("<8sIIQ32s")
ENTRY = struct.Struct("<IB32s")
MAGIC = b"NEOHOLO1"
LIMIT = 1 << 36


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).digest()


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


# libzstd's one-shot decoder uses the output buffer as its history window.
# Never allocate using a frame-supplied size or permit trailing frames.
lib = c.CDLL("libzstd.so.1")
for name, restype, args in [
    ("compressBound", c.c_size_t, [c.c_size_t]),
    ("compress", c.c_size_t, [c.c_void_p, c.c_size_t, c.c_char_p, c.c_size_t, c.c_int]),
    ("decompress", c.c_size_t, [c.c_void_p, c.c_size_t, c.c_char_p, c.c_size_t]),
    ("findFrameCompressedSize", c.c_size_t, [c.c_char_p, c.c_size_t]),
    ("getFrameContentSize", c.c_uint64, [c.c_char_p, c.c_size_t]),
    ("versionNumber", c.c_uint, []),
]:
    fn = getattr(lib, "ZSTD_" + name)
    fn.restype, fn.argtypes = restype, args


def transform(raw, mode, inverse=False):
    if mode == 0:
        return raw
    check(mode in (1, 2) and len(raw) % 2 == 0, "transform")
    if inverse:
        a = np.frombuffer(raw, "u1").reshape(2, -1).T.copy().view("<u2").ravel()
        if mode == 2:
            a = (a >> 1) | (a << 15)
        return a.tobytes()
    if mode == 2:
        a = np.frombuffer(raw, "<u2")
        raw = ((a << 1) | (a >> 15)).tobytes()
    return raw[::2] + raw[1::2]


def compress(raw):
    out = c.create_string_buffer(lib.ZSTD_compressBound(len(raw)))
    n = lib.ZSTD_compress(out, len(out), raw, len(raw), 3)
    check(0 < n <= len(out), "compression")
    return out.raw[:n]


def decode(frame, size, mode):
    check(0 < size <= BLOCK and lib.ZSTD_findFrameCompressedSize(frame, len(frame)) == len(frame)
          and lib.ZSTD_getFrameContentSize(frame, len(frame)) == size, "frame")
    out = c.create_string_buffer(size)
    check(lib.ZSTD_decompress(out, size, frame, len(frame)) == size, "decompression")
    return transform(out.raw, mode, True)


def encode(src, dst, size, expected):
    check(0 < size <= LIMIT and dst.tell() == 0, "size")
    n = (size + BLOCK - 1) // BLOCK
    header = HEADER.pack(MAGIC, BLOCK, n, size, bytes.fromhex(expected))
    dst.write(header)
    dst.write(bytes(n * ENTRY.size))
    index = bytearray()
    histogram = [0, 0, 0]
    raw_hash = hashlib.sha256()
    for i in range(n):
        raw = src.read(min(BLOCK, size - i * BLOCK))
        check(len(raw) == min(BLOCK, size - i * BLOCK), "short input")
        raw_hash.update(raw)
        modes = (0,) if len(raw) % 2 else (0, 1, 2)
        frame, mode = min(((compress(transform(raw, k)), k) for k in modes),
                          key=lambda pair: len(pair[0]))
        histogram[mode] += 1
        index.extend(ENTRY.pack(len(frame), mode, digest(raw)))
        dst.write(frame)
    check(not src.read(1) and raw_hash.hexdigest() == expected, "wrong source")
    dst.seek(HEADER.size)
    dst.write(index)
    dst.seek(0, 2)
    return histogram


class Reader:
    """One verified block of cache. Pass an independently trusted source digest."""

    def __init__(self, stream, expected):
        self.f = stream
        self.f.seek(0)
        raw = self.f.read(HEADER.size)
        check(len(raw) == HEADER.size, "header")
        magic, block, n, self.size, tag = HEADER.unpack(raw)
        check(magic == MAGIC and block == BLOCK and tag.hex() == expected
              and 0 < self.size <= LIMIT and n == (self.size + BLOCK - 1) // BLOCK, "identity")
        self.entries = []
        offset = HEADER.size + n * ENTRY.size
        for i in range(n):
            item = self.f.read(ENTRY.size)
            check(len(item) == ENTRY.size, "index")
            length, mode, h = ENTRY.unpack(item)
            size = min(BLOCK, self.size - i * BLOCK)
            check(mode <= 2 and (not mode or size % 2 == 0)
                  and 0 < length <= lib.ZSTD_compressBound(size), "entry")
            self.entries.append((offset, length, size, mode, h))
            offset += length
        check(self.f.seek(0, 2) == offset, "extent")
        self.cached = (-1, b"")
        self.loads = 0
        self.ready = False
        # Bind the complete in-memory index to the independently pinned original.
        full = hashlib.sha256()
        for i in range(n):
            full.update(self._load(i))
        check(full.hexdigest() == expected, "untrusted index")
        self.ready = True

    def _load(self, i):
        if self.cached[0] != i:
            offset, length, size, mode, h = self.entries[i]
            self.f.seek(offset)
            frame = self.f.read(length)
            check(len(frame) == length, "short frame")
            raw = decode(frame, size, mode)
            check(digest(raw) == h, "corrupt block")
            self.cached = (i, raw)
            self.loads += 1
        return self.cached[1]

    def read_at(self, offset, length):
        check(self.ready and 0 <= length <= BLOCK and 0 <= offset <= self.size - length, "read range")
        if not length:
            return b""
        i, start = divmod(offset, BLOCK)
        first = self._load(i)[start:start + length]
        if len(first) < length:
            return first + self._load(i + 1)[:length - len(first)]
        return first


def pack(path, target, expected=PILOT):
    check(not path.is_symlink() and path.is_file() and not target.exists()
          and not target.is_symlink(), "use a fresh destination")
    pending = target.with_name(target.name + ".pending")
    start = time.monotonic()
    size = path.stat().st_size
    with path.open("rb") as src, pending.open("xb") as dst:
        counts = encode(src, dst, size, expected)
        dst.flush()
        os.fsync(dst.fileno())
    with pending.open("rb") as stream:
        reader = Reader(stream, expected)
        check(reader.size == size, "restored size")
    h = sha(pending)
    # Linux renameat2, no replacement even if another publisher won the race.
    libc = c.CDLL(None, use_errno=True)
    if libc.renameat2(-100, os.fsencode(pending), -100, os.fsencode(target), 1):
        raise OSError(c.get_errno(), "publish archive")
    fd = os.open(target.parent, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    check(sha(target) == h, "published archive changed")
    return dict(original=size, source_sha256=expected, archive=target.stat().st_size,
                archive_sha256=h, modes=counts, zstd=lib.ZSTD_versionNumber(),
                seconds=round(time.monotonic() - start, 3),
                peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("source", type=Path)
    cli.add_argument("target", type=Path)
    cli.add_argument("--sha256", default=PILOT)
    args = cli.parse_args()
    print(json.dumps(pack(args.source, args.target, args.sha256), sort_keys=True))
