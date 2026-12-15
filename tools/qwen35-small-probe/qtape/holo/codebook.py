"""Stock V14 OP 52 with observed Qwen calibration coordinates. Independent host oracle."""
import hashlib
import math
import struct

import numpy as np

GUEST = "430958a56c1357986ed53deb2b83301496f15a42dcfeca0e94e6b7497ab981d7"
TRIALS = ((0xA55A, 0x52525252), (0xDD81, 7131), (0x32CB, 316), (0x0F0F, 2145))


def books(values):
    raw = np.asarray(values, dtype=float)
    if raw.shape != (16, 64) or not np.isfinite(raw).all() or np.linalg.matrix_rank(raw) != 16:
        raise ValueError("V14 basis")
    qr, r = np.linalg.qr(raw.T)
    q = np.sign(r.diagonal())[:, None]*qr.T
    bipolar = np.random.default_rng(80634).choice([-1., 1.], (2, 16, 64))/8
    stack = np.stack((raw/np.linalg.norm(raw, axis=1, keepdims=True), q, *bipolar))
    return np.rint(stack*4096).astype("<i2")


def keep(index, seed):
    x = (seed ^ 0xda4a6e52 ^ (index*0x9e3779b9)) & 0xffffffff
    for shift, mul in ((16, 0x7feb352d), (15, 0x846ca68b)):
        x = ((x ^ (x >> shift))*mul) & 0xffffffff
    return (x ^ (x >> 16)) % 100 >= 25


def signed(x):
    return (x+2**31) % 2**32 - 2**31


def oracle(bank, query, bits, seed):
    a, b = (x.astype(np.int64) for x in (bank, query))
    gram = abs((a @ a.T) >> 12)[np.triu_indices(16, 1)]
    rms = math.isqrt(int(((gram*gram >> 4).sum()//120) << 4))
    signs = np.array([(bits >> i) & 1 for i in range(16)])
    packet = (2*signs-1) @ a
    surviving = [keep(d, seed) for d in range(64)]
    retrieval = [int(np.sum((signed(b @ z)>0) == signs))
                 for z in (packet, packet*surviving)]
    pairing = 8+(np.arange(8)*3+1)%8
    bound = ((a[:8]*a[pairing]) >> 6).sum(0)
    products = (b[:8, None, :]*b[None, 8:, :]) >> 8
    # Mirror the stock sentinel and first winner convention.
    scores = signed(products @ bound)
    winners = 8+scores.argmax(axis=1)
    winners[scores.max(axis=1) <= -2000000000] = 8
    return dict(gram_max_q12=int(gram.max()), gram_rms_q12=rms,
                ret_0pct=retrieval[0], ret_25pct=retrieval[1],
                bind_8=int(sum(winners == pairing)))


def check(arm_data, bank, bits, seed):
    if len(arm_data) != 4:
        raise ValueError("arm count")
    for j, row in enumerate(arm_data):
        metrics = oracle(bank[min(j, 2)], bank[j], bits, seed)
        if any(row[key] != value for key, value in metrics.items()):
            raise ValueError("V14 integer control")


def evaluate(rig, api, profile):
    bank = books(profile)
    rig.guest = api["pinned"]("relay-v14", GUEST)
    (inv,), _ = rig.boot(42, b"", 17)
    if not any(x["op"] == 52 for x in inv["modules"]):
        raise ValueError("V14 missing")
    outputs = []
    for bits, seed in TRIALS:
        raw = struct.pack("<II", bits, seed)+bank.tobytes()
        (d,), tag = rig.boot(52, raw, 17)
        if not (d["opcode"] == 52 and d["initrd_sha256"] == tag and d["tape_bytes"] == 16384
                and d["nk_skip_uncompute_detected"] and d["tape_restored_exact"]
                and d["sha_tape_before"] == d["sha_tape_after"]):
            raise ValueError("V14 loan")
        check(d["arms"], bank, bits, seed)
        outputs.append(dict(bits=bits, seed=seed, packet=tag, tape=d["sha_tape_after"],
                            remaining=sum(keep(x, seed) for x in range(64)), arms=d["arms"]))
    return dict(guest=GUEST, bank=hashlib.sha256(bank.tobytes()).hexdigest(), trials=outputs)
