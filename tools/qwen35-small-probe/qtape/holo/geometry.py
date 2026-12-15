"""Train-only frames for a directional sender and a receiver with a private heading."""
import numpy as np


def matrix(a, cols=None):
    a = np.asarray(a, dtype=np.float64)
    if a.ndim != 2 or not len(a) or (cols is not None and a.shape[1] != cols) or not np.isfinite(a).all():
        raise ValueError("invalid finite matrix")
    return a


def normalize(rows):
    a = matrix(rows)
    s = np.linalg.norm(a, axis=1, keepdims=True)
    if np.min(s) < 1e-10:
        raise ValueError("degenerate state")
    return a/s


def circle(n, shift=0.0):
    a = (np.arange(n) + shift) * (2*np.pi/n)
    return np.stack([np.cos(a), np.sin(a)], axis=1)


def action(goal, heading):
    """Local forward and left components in the receiver's private frame."""
    g, b = matrix(goal, 2), matrix(heading, 2)
    return np.stack([g @ b.T, g @ np.column_stack((-b[:, 1], b[:, 0])).T],
                    axis=-1).reshape(-1, 2)


def observations(message, private):
    a = matrix(message, 1024)
    b = matrix(private, 1024)
    return ((a[:, None, :] + b[None, :, :]) / np.sqrt(2)).reshape(-1, 1024)


class Regression:
    """Fixed ridge. No held-out scale, target, sample or rank selection."""

    def __init__(self, x, y):
        x, y = matrix(x), matrix(y)
        if len(x) != len(y):
            raise ValueError("unpaired")
        self.center = x.mean(0)
        self.base = y.mean(0)
        self.scale = np.maximum(x.std(0), 1.e-6)
        x = (x-self.center)/self.scale
        variance = np.sum(x*x)/len(x)
        if variance <= 0:
            raise ValueError("no training variance")
        gram = x @ x.T
        gram.flat[::len(gram)+1] += 0.002*variance
        self.w = x.T @ np.linalg.solve(gram, y-self.base)

    def __call__(self, x):
        return self.base + ((matrix(x, len(self.center))-self.center)/self.scale) @ self.w


class Frame:
    """Ordered 32 anchor similarities plus four independent model row readings."""

    def __init__(self, hidden, qkv, codec):
        h = matrix(hidden, 1024)
        if len(h) != 32 or len(qkv) != 8192:
            raise ValueError("anchor geometry")
        self.center = h.mean(0)
        unit = self.prepare(h)
        self.bank = codec["bf16"](unit) + qkv
        self.weights = matrix(codec["floats"](self.bank).reshape(36, 1024))
        p = unit.astype(np.float32) @ self.weights.T
        self.mean = p.mean(0)
        self.scale = np.maximum(p.std(0), 1.e-8)
        # Independent principal axes. Signs and orientations are unconstrained.
        _, s, vt = np.linalg.svd((p-self.mean)/self.scale, full_matrices=False)
        if s[7] < 1.e-8:
            raise ValueError("rank")
        self.axes = vt[:8].T
        self.training = self.project(p)

    def prepare(self, hidden):
        return normalize(matrix(hidden, 1024)-self.center).astype("<f4")

    def project(self, profiles):
        return ((matrix(profiles, 36)-self.mean)/self.scale) @ self.axes


def orthogonal(a, b):
    a, b = matrix(a), matrix(b)
    if a.shape != b.shape or len(a) <= a.shape[1]:
        raise ValueError("anchor pairing")
    u, s, vt = np.linalg.svd(a.T @ b, full_matrices=False)
    if s[-1] <= 1.e-10:
        raise ValueError("unidentifiable rotation")
    r = u @ vt
    if not np.allclose(r.T @ r, np.eye(len(r)), rtol=0, atol=1.e-10):
        raise ValueError("rotation")
    return r


def evaluate(pred, want):
    p, y = matrix(pred, 2), matrix(want, 2)
    if p.shape != y.shape:
        raise ValueError("missing actions")
    u = p / np.maximum(np.linalg.norm(p, axis=1, keepdims=True), 1.e-9)
    dot = np.clip(np.sum(u*y, axis=1), -1, 1)
    errors = np.degrees(np.arccos(dot))
    return dict(cosine=float(dot.mean()), mse=float(np.mean((p-y)**2)),
                degrees=float(errors.mean()), worst=float(errors.max()),
                within_22_5=int(np.sum(errors <= 22.5)))
