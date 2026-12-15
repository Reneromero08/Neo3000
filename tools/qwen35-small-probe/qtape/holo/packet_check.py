"""Independent read-only verification of private V12 input packets, using only Python."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import struct
import sys


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def scaled(x, shift):
    num, den = x.as_integer_ratio()
    return (num << shift)//den


def tape(seed):
    out = bytearray()
    for _ in range(4096):
        seed = (1664525*seed+1013904223) % 2**32
        out.extend(seed.to_bytes(4, "little"))
    return bytes(out)


def scatter(initial, products):
    # Simulate the first leaf's complete 4,608-byte physical update.
    out = bytearray(initial)
    for j, terms in enumerate(products):
        for lane in range(16):
            index = (4*lane+j)*72
            block = slice(index, index+72)
            old = int.from_bytes(initial[block], "little")
            new = (old + sum(terms[lane::16])) % (1 << 576)
            out[block] = new.to_bytes(72, "little")
    return bytes(out)


@lru_cache(maxsize=12)
def weights(data):
    return tuple(scaled(struct.unpack("<f", b"\0\0"+data[i:i+2])[0], 133)
                 for i in range(0, len(data), 2))


def validate(raw, row, profiles=None):
    need(sha(raw) == row["packet"], "packet")
    magic, version, op, flags, extent, tag, seed, pad = struct.unpack_from("<8s4I32s2I", raw)
    ir = raw[64:]
    need((magic, version, op, flags, extent, seed, pad) ==
         (b"HOLO140\0", 1, 44, 0, len(ir), row["seed"], 0) and sha(ir) == tag.hex(), "envelope")
    marker, v, count, steps, entry, flags = struct.unpack_from("<II4H", ir)
    need((marker, v, entry, flags) == (0x52493434, 1, 0, 0) and count == steps
         and count-2 in (9, 2, 4) and (count-2)*4 == row["scores"], "IR")
    prefix = 16 + 32*count
    clean = bytearray(ir)
    initial = tape(seed)
    need(sha(initial) == row["tape"], "start")
    dots = []
    bank = bytearray()
    for leaf in range(count-2):
        opcode, offset, n = struct.unpack_from("<III", ir, 16+32*leaf)
        need((opcode, n, offset) == (0x4e454f0c, 12304, 12304*leaf), "leaf")
        pos = prefix + offset
        arg = ir[pos:pos+n]
        need(struct.unpack_from("<III", arg) == (11, 200, 0), "head")
        need(int.from_bytes(arg[-4:], "little") == int(row["disabled"]), "switch")
        clean[pos+n-4:pos+n] = bytes(4)
        if not leaf:
            observation = arg[12:4108]
            values = [scaled(x, 149) for x in struct.unpack("<1024f", observation)]
        need(arg[12:4108] == observation, "observation")
        bank.extend(arg[4108:-4])
        w = weights(arg[4108:-4])
        terms = [[a*b for a,b in zip(values, w[j:j+1024], strict=True)]
                 for j in range(0, 4096, 1024)]
        if not leaf:
            midpoint = initial if row["disabled"] else scatter(initial, terms)
            need(sha(midpoint) == row["mid"], "midpoint")
        dots.extend([0]*4 if row["disabled"] else [sum(v) for v in terms])
    need(sha(b"".join(struct.pack("<d", x/(1<<282)) for x in dots)) == row["profile"], "sums")
    last = dots[-4:]
    need(row["consumer"] == (43 if last.index(max(last)) < 2 else 45), "consumer")
    if profiles is not None:
        profiles.append([x/(1<<282) for x in dots])
    return sha(clean), sha(bank), sha(observation)


def affine(columns, on, off):
    """Independent test of a positive per-coordinate scale, with intercept fixed
    by the disabled message. No held-out labels, fits or predictions are changed.
    """
    need(len(columns) == len(on) == len(off) and all(v == off[0] for v in off), "offset")
    residuals = []
    for j, xs in enumerate(zip(*columns, strict=True)):
        k = max(range(len(xs)),key=lambda i:abs(xs[i]))
        need(abs(xs[k]) > 0, "constant projection")
        gain = (on[k][j]-off[0][j])/xs[k]
        need(gain > 0, "orientation")
        for i,x in enumerate(xs):
            err = abs(on[i][j]-(off[0][j]+gain*x))
            need(err < 1e-10, "message not affine in guest profile")
            residuals.append(err)
    return max(residuals)


def verify(path, digest):
    raw = path.read_bytes()
    need(sha(raw) == digest, "record")
    data = json.loads(raw)
    rows = data["boots"]
    n = {"neo-relay-blind-20261215":64,"neo-relay-images-20261215":128,
         "neo-relay-recover-20261215":128,"neo-relay-confirm-20261215":261}[data["study"]]
    need(len(rows) == 2*n and {r["seed"] for r in rows} == {17}, "count or seed")
    signatures = []
    profiles = []
    for j, row in enumerate(rows):
        need(row["disabled"] == (j >= n) and len(bytes.fromhex(row["packet"])) == 32, "order")
        f = Path("runs") / ("v12-"+row["packet"]+".holo")
        need(f.is_file() and not f.is_symlink(), "source")
        signatures.append(validate(f.read_bytes(), row, profiles))
    need(signatures[:n] == signatures[n:], "unmatched intervention")
    _, banks, observations = zip(*signatures)
    need(len(set(banks)) == 1 and len(set(observations)) == n, "bank or stimuli")
    residual = []
    if n in (128,261):
        if "channels" in data:
            need(banks[0] == data["bank"],"paired bank")
            channels = [data["channels"][k] for k in ("native","recovered")]
        else:
            channels = [data]
        need(rows[0]["scores"] == 8*len(channels), "channel width")
        for j,ch in enumerate(channels):
            residual.append(affine([v[8*j:8*j+8] for v in profiles[:n]], ch["on"], ch["off"]))
    return dict(study=data["study"], source=digest, programs=2*n, matched_inputs=n,
                max_affine_errors=residual,
                midpoint_checks=2*n, distinct_observations=n, bank=banks[0],
                live_products=n*rows[0]["scores"]*1024,
                match_digest=sha("".join(x[0] for x in signatures[:n]).encode()),
                checker=sha(Path(__file__).read_bytes()))


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1]), sys.argv[2]), sort_keys=True))
