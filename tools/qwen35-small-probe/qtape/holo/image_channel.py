"""Unlabelled alignment of two frozen representations. No scoring or trial joins."""
import hashlib
import numpy as np

STUDY = "neo-relay-images-20261215"
SPLIT = (512, 768, 128)
COMMIT = "649e1720229cd4ecdcfe53051e98c98e9156cdce8d39db75937412f813b02306"
ARMS = ("aligned", "suppressed", "identity", "wrong", "compact")
WIDTH = 8


def check(condition, what):
    if not condition:
        raise ValueError(what)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def bind(x):
    return digest(np.ascontiguousarray(x, dtype="<f8").tobytes())


def finite(x, shape):
    a = np.asarray(x, dtype=float)
    check(a.shape == shape and np.isfinite(a).all(), "invalid tensor")
    return a


def sensor(reference, rows):
    # Unlabelled calibration only. Preserve relative ink distribution.
    delta = np.asarray(rows, float) - np.mean(reference, axis=0)
    size = np.linalg.norm(delta, axis=1, keepdims=True)
    check(size.min() > 1e-9, "degenerate image")
    return delta/size


def targets(images, labels):
    patches = images.astype(float).reshape(-1, 4, 2, 4, 2).sum((2, 4)).reshape(-1, 16)
    return np.column_stack((np.eye(10)[labels], patches/patches.sum(axis=1, keepdims=True)))


def principal(h, n):
    x = np.asarray(h, float) - np.mean(h, axis=0, dtype=float)
    _, s, vt = np.linalg.svd(x, full_matrices=False)
    check(s[n-1] > 1e-8, "insufficient rank")
    p = vt[:n]
    sign = np.sign(p[np.arange(n), abs(p).argmax(1)])
    return p*sign[:, None]


def scale(z, rows):
    std = z.std(axis=0)
    check(std.min() > 1e-10, "degenerate scale")
    return (rows - z.mean(axis=0))/std


def send(frames, run, rig, codec):
    n, _, m = SPLIT
    images = finite(frames, (n+m, 64))
    z = sensor(images[:n], images)
    a = np.random.default_rng(80631).normal(0, .02, (64, 1024))
    h = finite(run(z @ a), (n+m, 1024))
    x = (h-h[:n].mean(axis=0)).astype("<f4")
    bank = codec["bf16"](principal(h[:n], 16))
    basis = codec["floats"](bank).reshape(16, 1024)
    profile = x[:n].astype(float) @ basis.astype(float).T
    training = profile[:, :WIDTH]
    physical = bank[:WIDTH*2048]
    codes = []
    for suppressed in (False, True):
        rows = np.stack([rig.measure(v, physical, disabled=suppressed) for v in x[n:]])
        finite(rows, (m, WIDTH))
        if suppressed:
            check(not rows.any(), "nonzero disabled profile")
        else:
            check(len(np.unique(rows, axis=0)) == m, "duplicate live message")
        codes.append(scale(training, rows).tolist())
    return dict(frame=scale(training, training).tolist(), on=codes[0], off=codes[1],
                v14_source=profile[:64].T.tolist(), bank=digest(bank), hidden=bind(h))


def knn(train, query, y):
    d = ((query[:, None, :]-train[None, :, :])**2).sum(axis=2)
    return y[np.argsort(d, kind="stable", axis=1)[:, :5]].mean(axis=1)


def receive(data, encoder, g):
    n, l, m = SPLIT
    ref = finite(data["reference"], (n, 64))
    own = finite(data["examples"], (l, 64))
    labels = np.asarray(data["labels"])
    check(labels.shape == (l,) and labels.dtype.kind in "ui" and
          labels.min() >= 0 and labels.max() < 10, "readout labels")
    left = finite(data["frame"], (n, WIDTH))
    inputs = finite(data["messages"], (2, 2, m, WIDTH))
    check(np.all(inputs[1] == inputs[1, 0, 0]), "nonconstant suppression")
    for batch in inputs[0]:
        check(len(np.unique(batch, axis=0)) == m, "repeated message")
    check(set(map(tuple, inputs[0, 0])) == set(map(tuple, inputs[0, 1])), "changed stimuli")
    camera = np.random.default_rng(80632).normal(0, .04, (64, 384))
    z = sensor(ref, np.vstack([ref, own])) @ camera
    h = finite(encoder(z), (n+l, 384))
    basis = principal(h[:n], WIDTH)
    y = h @ basis.T
    codes = scale(y[:n], y)
    right = codes[:n]
    r = g.orthogonal(left, right)
    shuffled = np.random.default_rng(80633).permutation(n)
    rotations = dict(aligned=r, suppressed=r, identity=np.eye(WIDTH),
                     wrong=g.orthogonal(left, right[shuffled]))
    # Neither inverse sensor nor Procrustes sees readout labels.
    inverse = g.Regression(right, z[:n])
    train_x = codes[n:]
    train_y = targets(own, labels)
    readout = g.Regression(encoder(inverse(train_x)), train_y)
    result = {}
    for arm, rotation in rotations.items():
        views = []
        for batch in inputs[int(arm == "suppressed")]:
            hidden = encoder(inverse(batch @ rotation))
            views.append(finite(readout(hidden), (m, 26)).tolist())
        result[arm] = views
    result["compact"] = [knn(train_x, batch @ r, train_y).tolist() for batch in inputs[0]]
    return dict(predictions=result, map_hash=bind(r), calibration=bind(right), hidden=bind(h),
                orthogonality=float(np.linalg.norm(r.T@r-np.eye(WIDTH))),
                fit_error=float(np.mean((left@r-right)**2)))
