"""Prospective single-query protocol. Pure harness, no launch or result authority.

The coordinator owns the secret and the label join. Hand the prediction worker
only its fitted parameters and one 80-byte packet per request. Require a
separate, externally recorded commit before collection and before key reveal.
"""
from contextlib import contextmanager, nullcontext
import hashlib
import hmac
import json
import struct

import numpy as np

N = 64
DOMAIN = b"NEO Relay isolated v1\0"
PACKET = struct.Struct("<10d")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def matrix(value, shape):
    x = np.asarray(value, dtype=np.float64)
    require(x.shape == shape and np.isfinite(x).all(), "shape or nonfinite value")
    return x


def commit(secret):
    require(type(secret) is bytes and len(secret) == 32, "32-byte private seed")
    return hashlib.sha256(DOMAIN + secret).hexdigest()


def derive(secret, role):
    return [hmac.digest(secret, DOMAIN + role + bytes([i]), "sha256") for i in range(N)]


def directions(secret, role):
    require(role in (b"goal", b"heading"), "unknown private input")
    u = [(int.from_bytes(tag[:8], "big") >> 11) / 2**53 for tag in derive(secret, role)]
    require(len(set(u)) == N, "duplicate angle")
    angle = np.asarray(u) * (2*np.pi)
    return np.column_stack((np.cos(angle), np.sin(angle)))


def orders(secret):
    # Randomly relabel the second schedule by a single cycle. No query
    # occupies its first slot again. The scoring join never leaves the parent.
    first = np.argsort(derive(secret, b"presentation"))
    cycle = np.argsort(derive(secret, b"cycle"))
    second = first.copy()
    second[cycle] = first[np.roll(cycle, 1)]
    require(np.all(first != second), "fixed presentation slot")
    return first, second


def unpack(packet):
    require(type(packet) is bytes and len(packet) == PACKET.size, "expected only message and heading")
    values = matrix(PACKET.unpack(packet), (10,))
    require(abs(np.linalg.norm(values[8:])-1) < 1e-12, "unit heading required")
    return values[:8], values[8:]


def neural_receiver(run, rotation, adapter, readout, body):
    """Fit on historical training inputs only. Return 8 separate private views."""
    r = matrix(rotation, (8, 8))
    require(np.linalg.norm(r.T @ r - np.eye(8)) < 1e-10, "orthogonality")
    basis = matrix(body, (2, 1024))
    phase = np.exp(1j * np.arange(8) * (np.pi/4))

    def respond(packet):
        code, heading = unpack(packet)
        embedded = matrix(adapter(code[None, :] @ r), (1, 1024))
        private = complex(*heading) * phase
        views = np.column_stack((private.real, private.imag))
        x = (embedded + views @ basis) / np.sqrt(2)
        return matrix(readout(matrix(run(x), (8, 1024))), (8, 2))

    return respond


def capture(secret, expected, codes, make_receiver):
    """One arm. codes correspond to sender inputs in directions(secret, b'goal').
    make_receiver() returns a fresh callable or a context manager yielding one.
    """
    require(commit(secret) == expected, "seed commitment")
    messages = matrix(codes, (N, 8))
    packets = [PACKET.pack(*m, *h) for m, h in
               zip(messages, directions(secret, b"heading"), strict=True)]
    passes = []
    for schedule in orders(secret):
        output = np.empty((N, 8, 2))
        resource = make_receiver()
        with (resource if hasattr(resource, "__enter__") else nullcontext(resource)) as predict:
            for row in schedule:
                output[row] = matrix(predict(packets[row]), (8, 2))
        passes.append(output)
    require(np.allclose(*passes, rtol=0, atol=1e-10), "prediction depends on presentation order")
    return dict(seed_commitment=expected,
                packets=hashlib.sha256(b"".join(packets)).hexdigest(),
                views=passes[0].tolist(), reordered=passes[1].tolist())


def seal(record):
    data = json.dumps(record, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
    return hashlib.sha256(DOMAIN+b"prediction\0"+data).hexdigest()


def score(record, published, secret, expected, codes):
    """Run only after prediction seals have been published by the coordinator."""
    require(seal(record) == published, "prediction commitment")
    require(commit(secret) == expected == record["seed_commitment"], "seed commitment")
    goal = directions(secret, b"goal")
    heading = directions(secret, b"heading")
    sent = b"".join(PACKET.pack(*m, *h) for m, h in zip(matrix(codes, (N, 8)), heading, strict=True))
    require(hashlib.sha256(sent).hexdigest() == record["packets"], "wrong inputs")
    z = matrix(record["views"], (N, 8, 2))
    check = matrix(record["reordered"], z.shape)
    require(np.allclose(z, check, rtol=0, atol=1e-10), "order mismatch")
    target = (goal[:, 0]+1j*goal[:, 1]) * (heading[:, 0]-1j*heading[:, 1])
    raw = z[:, :, 0]+1j*z[:, :, 1]
    avg = np.mean(raw * np.exp(1j * np.arange(8) * (np.pi/4)), axis=1)

    def evaluate(pred):
        cos = (pred / np.maximum(abs(pred), 1e-9) * target.conj()).real
        err = np.rad2deg(np.arccos(np.clip(cos, -1, 1)))
        return dict(cosine=float(cos.mean()), degrees=float(err.mean()),
                    within_22_5=int((err <= 22.5).sum()))

    return dict(averaged=evaluate(avg), single=evaluate(raw[:, 0]), queries=N,
                neural_views_per_pass=N*8, presentation_passes=2)


def validate_codes(on, off):
    live, dead = (matrix(values, (N, 8)) for values in (on, off))
    require(len(np.unique(live, axis=0)) == N, "repeated live message")
    require(np.array_equal(dead, np.broadcast_to(dead[0], dead.shape)), "varying suppression")
    return live, dead


def collect_arms(secret, expected, on, off, factories):
    """Complete the paired controls before the private seed can be scored.

    on and off are the projected eight-coordinate outputs of the same sender
    frame. A zero raw profile projects to a constant, generally nonzero code.
    Each factory closes over training parameters only, never the schedule.
    """
    require(expected == commit(secret), "seed commitment")
    live, dead = validate_codes(on, off)
    require(set(factories) == {"aligned", "unaligned", "wrong_pairs", "analytic"}, "receiver set")
    return {k: capture(secret, expected, dead if k == "suppressed" else live,
                       factories["aligned" if k == "suppressed" else k])
            for k in ("aligned", "suppressed", "unaligned", "wrong_pairs", "analytic")}


def grade_arms(records, published, secret, expected, on, off):
    """The compact solver is mandatory and is reported separately from transfer."""
    require(seal(records) == published, "arm commitment")
    on, off = validate_codes(on, off)
    require(set(records) == {"aligned", "suppressed", "unaligned", "wrong_pairs", "analytic"},
            "incomplete controls")
    arms = {k: score(v, seal(v), secret, expected, off if k == "suppressed" else on)
            for k, v in records.items()}
    main = arms["aligned"]["averaged"]
    negative = max(arms[k]["averaged"]["cosine"]
                   for k in ("suppressed", "unaligned", "wrong_pairs"))
    single = arms["aligned"]["single"]
    return dict(arms=arms, margin=main["cosine"]-negative,
                transfer=(main["within_22_5"] >= 48 and main["cosine"] >= .8 and
                          main["cosine"]-negative >= .4),
                rotation_improves=(main["within_22_5"] > single["within_22_5"] and
                                   main["cosine"] > single["cosine"]),
                error_minus_geometry_deg=main["degrees"]-arms["analytic"]["averaged"]["degrees"])


def geometric_receiver(rotation, adapter, base):
    """Analytic control from the identical message and private heading."""
    r = matrix(rotation, (8, 8))
    inverse = np.linalg.pinv(matrix(base, (2, 1024)))
    phase = np.exp(-1j*np.arange(8)*np.pi/4)

    def respond(packet):
        code, heading = unpack(packet)
        estimate = matrix(adapter(code[None, :] @ r), (1, 1024)) @ inverse
        z = complex(*estimate[0])
        require(abs(z) > 1e-10, "degenerate geometry")
        actions = z/abs(z) * complex(*heading).conjugate() * phase
        return np.column_stack((actions.real, actions.imag))

    return respond


def sender(run, rig, codec, base, goals):
    """Generate N codes and matched write-suppressed codes. Never pass headings."""
    import geometry as g

    base = matrix(base, (2, 1024))
    goals = matrix(goals, (N, 2))
    frame = g.Frame(run(g.circle(32) @ base), rig.qkv, codec)
    states = frame.prepare(run(goals @ base))
    on = np.stack([rig.measure(x, frame.bank) for x in states])
    off = np.stack([rig.measure(x, frame.bank, disabled=True) for x in states])
    require(not matrix(off, (N, 36)).any(), "nonzero suppressed profile")
    return frame.training, frame.project(matrix(on, (N, 36))), frame.project(off)


def fit_receivers(train_run, rig, codec, anchors, base, body, open_run):
    """Prepare each receiver from calibration only. Supply a reset run per pass.
    open_run() must yield a managed worker for 512 positions.
    """
    import exchange
    import geometry as g

    base, body = (matrix(x, (2, 1024)) for x in (base, body))
    anchor_inputs = g.circle(32) @ base
    frame = g.Frame(train_run(anchor_inputs), rig.qkv, codec)
    x = matrix(anchors, (32, 8))
    r = g.orthogonal(x, frame.training)
    wrong = g.orthogonal(x, np.roll(frame.training, 8, axis=0))
    adapter = g.Regression(frame.training, anchor_inputs)
    readout, _, _ = exchange.train_actions(g, train_run, base, body)

    def factory(rotation):
        @contextmanager
        def managed():
            with open_run() as run:
                yield neural_receiver(run, rotation, adapter, readout, body)
        return managed

    return dict(aligned=factory(r), unaligned=factory(np.eye(8)), wrong_pairs=factory(wrong),
                analytic=lambda: geometric_receiver(r, adapter, base))
