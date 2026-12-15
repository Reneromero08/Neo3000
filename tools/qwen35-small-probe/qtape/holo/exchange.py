"""Blind, continuous transfer experiment. Only the scorer joins both private angles."""
import hashlib
from itertools import permutations
from pathlib import Path
import runpy
import sys
import time
from types import SimpleNamespace

import numpy as np

FORWARD = "767571f46eb072ce03ce89895eca45e01fc25c34e9004fa8e550722f5f3dc389"
GEOMETRY = "da3ff1d3ac9792fc3f9d9bddf6273b3bd99235287619c43abc2836bfdd33fbbf"
STRICT = "852b27bb7edf12ee60f29b85ee404c5b3addc35153505762751010cc6942c663"
PREVIOUS = "09718bf50e623d52bf44934fc87bae8c0cc4cb5c796f39f696b21d1a5403d29a"
ID = "neo-holo-bearing-20261215"
NEXT = "neo-holo-compass-20261215"
FIRST = "e9fd2a6a17ac974563e8c5001d375e3122c4541abbaa411fac64dd369c96c2d8"


def sha(x):
    return hashlib.sha256(np.ascontiguousarray(x).tobytes()).hexdigest()


def audit_shuffle(g, grid, target):
    """Exact randomization over all 8! assignments, preserving entire heading blocks."""
    normalized = grid/np.maximum(np.linalg.norm(grid, axis=2, keepdims=True), 1.e-9)
    cross = np.einsum("ijk,ljk->il", normalized, target.reshape(8, 8, 2))/64
    true = float(np.trace(cross))
    count = sum(sum(cross[row, i] for i, row in enumerate(order)) >= true-1.e-12
                for order in permutations(range(8)))
    return dict(assignments=40320, at_least_as_good=int(count), p=count/40320)


def send(rig, g, api, run, base, goals):
    frame = g.Frame(run(g.circle(32) @ base), rig.qkv, api)
    hidden = run(goals @ base)
    states = frame.prepare(hidden)
    on = np.stack([rig.measure(x, frame.bank) for x in states])
    off = np.stack([rig.measure(x, frame.bank, disabled=True) for x in states])
    api["need"](not off.any() and np.unique(on, axis=0).shape[0] == 8, "message diversity")
    # This diagnostic uses 32 ordered approximate cosines. J alone is not sent.
    j = np.mean(np.sort(on[:, :32], axis=1)[:, -5:])
    masked = on.copy()
    masked[:, 32:] = frame.mean[32:]
    return dict(anchors=frame.training, on=frame.project(on), off=frame.project(off),
                masked=frame.project(masked), j=float(j), bank=sha(frame.bank), hidden=sha(hidden))


def train_actions(g, run, base, body):
    direction = g.circle(24)
    rows = g.observations(direction @ base, direction @ body)
    targets = g.action(direction, direction)
    blocks = []
    for panel in np.array_split(rows, 6):
        blocks.append(run(panel))
        print("action training", len(blocks)*len(panel), flush=True)
    h = np.vstack(blocks)
    return g.Regression(h, targets), g.Regression(rows, targets), sha(h)


def receive(rig, g, api, run, msg, base, body, heading):
    """No held-out bearing or requested action enters the receiver."""
    anchor_inputs = g.circle(32) @ base
    b = g.Frame(run(anchor_inputs), rig.qkv, api)
    r = g.orthogonal(msg["anchors"], b.training)
    adapter = g.Regression(b.training, anchor_inputs)
    readout, linear, history = train_actions(g, run, base, body)
    wrong = g.orthogonal(msg["anchors"], np.roll(b.training, 8, axis=0))
    embeddings = {
        "aligned": adapter(msg["on"] @ r),
        "suppressed": adapter(msg["off"] @ r),
        "unaligned": adapter(msg["on"]),
        "wrong_pairs": adapter(msg["on"] @ wrong),
        "without_qkv": adapter(msg["masked"] @ r),
    }
    predictions = {}
    evidence = {}
    for mode, mapped in embeddings.items():
        x = g.observations(mapped, heading @ body)
        # Every intervention forwards the complete 8 by 8 panel, including duplicates.
        h = run(x)
        pred = readout(h)
        predictions[mode] = pred
        evidence[mode] = dict(input=sha(x.astype("<f4")), hidden=sha(h), actions=sha(pred))
        print("receiver", mode, len(pred), flush=True)
    # Re-pair entire blocks after deterministic isolated execution. A message is
    # reused for all eight headings, never treated as eight independent sends.
    grid = predictions["aligned"].reshape(8, 8, 2)
    predictions["shifted_messages"] = np.roll(grid, 2, axis=0).reshape(-1, 2)
    predictions["shifted_heading"] = np.roll(grid, 2, axis=1).reshape(-1, 2)
    predictions["linear_input"] = linear(g.observations(embeddings["aligned"], heading @ body))
    # Matched compact upper control: given the learned message, solve the 2-D
    # geometry directly instead of claiming an advantage over elementary math.
    estimate = g.normalize(embeddings["aligned"] @ np.linalg.pinv(base))
    predictions["analytic"] = g.action(estimate, heading)
    return predictions, estimate, dict(receiver=evidence, map=sha(r), train=history,
                                       orthogonal_error=float(np.linalg.norm(r.T@r-np.eye(8))),
                                       receiver_bank=sha(b.bank))


def score(g, pred, estimate, goals, heading):
    want = g.action(goals, heading)
    metrics = {k: g.evaluate(y, want) for k, y in pred.items()}
    grid = pred["aligned"].reshape(8, 8, 2)
    permutation = audit_shuffle(g, grid, want)
    comparison = ("suppressed", "shifted_messages", "shifted_heading", "linear_input", "wrong_pairs")
    main = metrics["aligned"]
    delta = main["cosine"] - max(metrics[k]["cosine"] for k in comparison)
    return dict(metrics=metrics, permutation=permutation, direction=g.evaluate(estimate, goals),
                control_margin=delta, alignment_gain=main["cosine"]-metrics["unaligned"]["cosine"],
                accepted=bool(main["cosine"] >= .8 and main["within_22_5"] >= 48 and
                              delta >= .4 and permutation["p"] < .01),
                # Store actions so scoring, block pairing and the angular gate can be replayed.
                predictions={k: x.tolist() for k, x in pred.items()}, recovered=estimate.tolist())


def combine_views(rows):
    """Group average over rotations of the *private* input only.

    Each bearing is processed separately. In this balanced heading orbit,
    the eight required forward results are already present for that bearing.
    Never pool different senders or use the true direction to rotate back.
    """
    a = np.asarray(rows, dtype=np.float64)
    if a.shape != (64, 2) or not np.isfinite(a).all():
        raise ValueError("view panel")
    a = a.reshape(8, 8, 2)
    out = np.zeros_like(a)
    for step in range(8):
        phi = step*np.pi/4
        c, s = np.cos(phi), np.sin(phi)
        out += np.roll(a, -step, axis=1) @ np.array([[c, s], [-s, c]])
    return out.reshape(64, 2)/8


def execute(compass=False):
    path = Path("bin") / ("holo-forward-" + FORWARD[:14])
    if path.is_symlink() or sha(path.read_bytes()) != FORWARD:
        raise ValueError("forward")
    f = runpy.run_path(str(path))
    api = f["tape_api"]()
    g = SimpleNamespace(**runpy.run_path(api["pinned"]("holo-geometry", GEOMETRY)))
    rig = api["Rig"]()
    rig.worker = api["pinned"]("holo-latent", STRICT)
    f["predecessor"](rig, f["PARITY"], PREVIOUS)
    if compass:
        f["predecessor"](rig, ID, FIRST)
    rig.open_archive()
    # Three independent, fixed 2-D sensory planes in the 1,024-D input space.
    basis = np.random.default_rng(131215).normal(0, .02, (3, 2, 1024))
    phases = (.619, .293) if compass else (.37, .73)
    goals, heading = (g.circle(8, t) for t in phases)
    stats = []
    ticket = f["claim"](rig, NEXT if compass else ID)
    start = time.monotonic()
    with f["worker"](rig, "holo", stats) as run:
        msg = send(rig, g, api, run, basis[0], goals)
    print("sender closed", len(rig.log), "OP 44 programs", flush=True)
    with f["worker"](rig, "holo", stats) as run:
        pred, estimate, record = receive(rig, g, api, run, msg, basis[1], basis[2], heading)
    if compass:
        record.update(first=FIRST, phases=phases,
                      views={key: rows.tolist() for key, rows in pred.items() if key != "analytic"})
        pred = {k: combine_views(v) if k != "analytic" else v for k, v in pred.items()}
        for k, item in record["receiver"].items():
            item["views"] = item["actions"]
            item["actions"] = sha(pred[k])
    result = score(g, pred, estimate, goals, heading)
    result.update(workers=stats, elapsed=round(time.monotonic()-start, 3),
                  geometry=GEOMETRY, forward=FORWARD, strict_worker=STRICT, predecessor=PREVIOUS,
                  sender=dict(hidden=msg["hidden"], anchors=sha(msg["anchors"]), bank=msg["bank"],
                              on=msg["on"].tolist(), off=sha(msg["off"]), j=msg["j"]), **record)
    f["publish"](rig, ticket, result)
    print("accepted", result["accepted"], result["metrics"]["aligned"])


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--compass"]):
        raise SystemExit("expected no arguments or --compass")
    execute(sys.argv[1:] == ["--compass"])
