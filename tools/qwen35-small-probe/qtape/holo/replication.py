"""Offline coordinator. Join labels only after recording the predictions in Git."""
import json
from pathlib import Path

import numpy as np

import blind as b
import isolate as i


def encode(array):
    return np.asarray(array, dtype="<f8").tobytes()


def request(secret, sender):
    i.require(b.commit(secret) == i.COMMITMENT and i.sha(encode(b.directions(secret,b"goal"))) == i.GOALS,
              "opening")
    live, dead = b.validate_codes(sender["on"], sender["off"])
    wire = bytearray(encode(b.matrix(sender["anchors"], (32, 8))))
    h = b.directions(secret, b"heading")
    for codes in (live, dead):
        for order in b.orders(secret):
            for k in order:
                wire.extend(b.PACKET.pack(*codes[k], *h[k]))
    i.unpack_request(bytes(wire), b)
    return bytes(wire)


def rejoin(secret, sender, receiver):
    """Normalize received views to the committed sample order. No scoring here."""
    wire = request(secret, sender)
    i.require(receiver["inputs"] == i.sha(wire), "receiver data")
    _, packets = i.unpack_request(wire, b)
    records = {}
    orders = b.orders(secret)
    i.require(set(receiver["views"]) == set(i.ARMS), "arm set")
    for name, raw in receiver["views"].items():
        values = b.matrix(raw, (2, b.N, 8, 2))
        x, y = (a[np.argsort(p)] for a, p in zip(values, orders, strict=True))
        i.require(np.allclose(x, y, atol=1e-10, rtol=0), "order instability")
        group = packets[2 if name == "suppressed" else 0]
        rows = b"".join(group[j] for j in np.argsort(orders[0]))
        records[name] = dict(seed_commitment=i.COMMITMENT, packets=i.sha(rows),
                             views=x.tolist(), reordered=y.tolist())
    return records


def read(path, role, controller):
    d = json.loads(Path(path).read_bytes())
    i.require(d["role"] == role and d["study"] == i.STUDY and d["commitment"] == i.COMMITMENT
              and d["controller"] == controller and d["oom"] == d["swap"] == 0 and
              d["minimum_available"] > 6 << 30, "record identity or resources")
    expected = [96] if role == "sender" else [608]+[512]*8
    i.require([x["observations"] for x in d["workers"]] == expected and
              all(x["mode"] == "holo" and x["sent"] > 1 << 30 for x in d["workers"]), "loads")
    if role == "sender":
        i.require(d["inputs"] == i.GOALS and len(d["boots"]) == 128, "challenge or boots")
        for j, row in enumerate(d["boots"]):
            i.require(row["scores"] == 36 and row["disabled"] == (j >= 64)
                      and (row["tape"] == row["mid"]) == row["disabled"], "tape")
            if j >= 64:
                i.require(row["profile"] == i.sha(bytes(36*8)), "suppression")
    else:
        i.require(d["boots"] == [], "unexpected receiver VM")
    return d
