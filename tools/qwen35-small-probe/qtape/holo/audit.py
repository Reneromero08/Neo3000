"""Offline replay of the archived controls and blind action scores. No model or VM."""
import hashlib
from itertools import permutations
import json
from pathlib import Path

import numpy as np

import exchange
import geometry as g
import holo
import steer
import tape

LAB = Path(__file__).resolve().parents[4] / "lab"
BINDINGS = {
    "v12-weights": "0c845b1736dc6ce3c067e8bbb3182de4b0c10142c65542b691e763c4338e7e2c",
    "embeddings": "09718bf50e623d52bf44934fc87bae8c0cc4cb5c796f39f696b21d1a5403d29a",
    "bearing": "e9fd2a6a17ac974563e8c5001d375e3122c4541abbaa411fac64dd369c96c2d8",
    "compass": "090fbadb00c2d6ba00d4c9bfa97cb923bca7d0f87a8fea591b6431884f49b984",
    "steer": "84c21a08d827bbf65b189dfd104ee94edec06fb98ebfc33f8e42c2f795a0327c",
}


def require(ok, what):
    if not ok:
        raise ValueError(what)


def load(key):
    name = "neo-holo-" + key + "-20261215"
    raw = (LAB / (name+".json")).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == BINDINGS[key], "changed evidence " + key)
    d = json.loads(raw)
    require(d["id"] == name, "wrong experiment")
    if key != "steer":
        require(d["archive"] == tape.PACKED and d["guest"] == tape.GUEST and
                d["codec"] == tape.CODEC and d["swap"] == d["oom"] == 0 and
                d["minimum_available"] > 6 << 30, "identity/resources")
    return d


def check_weights(weights, hidden):
    a, b, off = weights["boots"]
    require(a["profile"] == b["profile"] != off["profile"] and
            a["tape"] != b["tape"] and a["tape"] == off["tape"] and
            a["consumer"] == b["consumer"] != off["consumer"] and
            all(x["scores"] == 36 and (x["mid"] == x["tape"]) == x["disabled"]
                for x in weights["boots"]), "weight ablation")
    require(hidden["hidden"][0] == hidden["hidden"][1] and hidden["distinct"] == 6
            and hidden["parity"] and hidden["qkv"] == weights["qkv"], "forward equality")
    dense, packed = hidden["workers"]
    require(dense["reads"] == dense["sent"] == 0 and
            packed["reads"] > 0 and (1 << 30) < packed["sent"] < 3*holo.SIZE and
            dense["observations"] == packed["observations"] == 7, "loader selection")


def check_panel(record, compass):
    require(record["geometry"] == exchange.GEOMETRY and record["worker"] == exchange.STRICT and
            record["predecessor"] == BINDINGS["embeddings"] and
            record["orthogonal_error"] < 1.e-10, "alignment")
    require([w["observations"] for w in record["workers"]] == [40, 928] and
            all(w["mode"] == "holo" and (1 << 30) < w["sent"] < 3*holo.SIZE
                for w in record["workers"]), "worker boundaries")
    boots = record["boots"]
    require(len(boots) == 16 and len({x["profile"] for x in boots[:8]}) == 8, "unique messages")
    for i, boot in enumerate(boots):
        require(boot["scores"] == 36 and boot["disabled"] == (i >= 8) and
                (boot["mid"] == boot["tape"]) == (i >= 8), "tape")
        if i >= 8:
            require(boot["profile"] == tape.sha(bytes(36*8)), "disabled data")
    a, b = (.619, .293) if compass else (.37, .73)
    target = g.action(g.circle(8, a), g.circle(8, b))
    pred = {k: np.asarray(v) for k, v in record["predictions"].items()}
    if compass:
        require(record["first"] == BINDINGS["bearing"] and record["phases"] == [a, b], "follow-up")
        for k, v in record["views"].items():
            # Independently evaluate the complex first harmonic per sender.
            views = np.asarray(v).reshape(8, 8, 2)
            phase = np.exp(2j*np.pi*np.arange(8)/8)
            fixed = ((views[:, :, 0]+1j*views[:, :, 1])*phase).mean(1)
            restored = (fixed[:, None]/phase).ravel()
            np.testing.assert_allclose(restored, pred[k][:, 0]+1j*pred[k][:, 1], atol=1.e-10)
        raw = g.evaluate(record["views"]["aligned"], target)
        print("paired single view", raw)
    for k, data in record["receiver"].items():
        require(exchange.sha(pred[k]) == data["actions"], "actions")
        if compass:
            require(exchange.sha(np.asarray(record["views"][k])) == data["views"], "views")
    grid = pred["aligned"].reshape(8, 8, 2)
    for ax, name in enumerate(("shifted_messages", "shifted_heading")):
        np.testing.assert_allclose(np.roll(grid, 2, axis=ax).reshape(64, 2), pred[name], atol=1.e-10)
    for k, p in pred.items():
        for field, value in g.evaluate(p, target).items():
            require(abs(record["metrics"][k][field]-value) < 1.e-7, k+" "+field)
    # Every possible association of the eight whole message blocks.
    unit = grid / np.maximum(np.linalg.norm(grid, axis=2, keepdims=True), 1.e-9)
    agreement = unit.reshape(8, 16) @ target.reshape(8, 16).T
    indices = np.array(list(permutations(range(8))))
    scores = agreement[indices, np.arange(8)].sum(1)/64
    hits = int(np.sum(scores >= scores[0]-1.e-12))
    require(record["permutation"]["at_least_as_good"] == hits and
            record["permutation"]["p"] == hits/40320, "block permutation")
    m = record["metrics"]
    worst = max(m[k]["cosine"] for k in ("suppressed", "shifted_messages", "shifted_heading",
                                          "linear_input", "wrong_pairs"))
    ok = (scores[0] >= .8 and m["aligned"]["within_22_5"] >= 48 and
          scores[0] - worst >= .4 and hits/40320 < .01)
    if compass:
        ok = ok and scores[0] > raw["cosine"] and m["aligned"]["within_22_5"] > raw["within_22_5"]
    require(bool(ok) == record["accepted"], "gate")
    print(record["id"], "accepted", bool(ok), "cosine", round(scores[0], 5),
          "within 22.5", m["aligned"]["within_22_5"], "permutation count", hits)
    return bool(ok)


def check_steer(record, panel):
    require(record["source"] == BINDINGS["bearing"] and record["tamper_rejected"]
            and record["guest"] == steer.GUEST and record["compiler"] == steer.COMPILER,
            "steering source")
    for i, row in zip(steer.ROWS, record["rows"], strict=True):
        _, scores, k = steer.witness(panel["predictions"]["aligned"][i], record["source"], i)
        require(i == row["index"] and row["sector"] == k and row["nodes"] == [0, 1+k//2, 3+k]
                and row["logits"] == scores and row["consumer"] == (43 if k%2 == 0 else 45),
                "steering")


if __name__ == "__main__":
    check_weights(load("v12-weights"), load("embeddings"))
    first = load("bearing")
    require(not check_panel(first, False), "historical miss")
    second = load("compass")
    require(check_panel(second, True), "follow-up")
    require(all(first[k] == second[k] for k in ("train", "map", "receiver_bank", "qkv"))
            and first["sender"]["anchors"] == second["sender"]["anchors"], "changed fit")
    check_steer(load("steer"), first)
    print("Verified offline receipts. No new inference.")
