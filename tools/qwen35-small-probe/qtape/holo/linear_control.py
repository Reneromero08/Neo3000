"""Parallel model-free controls. No model, guest loan or fitting on hidden targets."""
import json
import sys

import numpy as np

import geometry
import image_audit as audit
import image_channel as c
import tape
import uncertainty
import within_digit


class Direct:
    def measure(self, obs, bank, disabled):
        if disabled:
            return np.zeros(c.WIDTH)
        return tape.floats(bank).reshape(c.WIDTH, -1).astype(float) @ obs


def identity(x):
    return x


def solve(data, sender):
    """Apply exactly the same fitting code with identity in place of MiniLM."""
    x, _, orders = data
    n, l, m = c.SPLIT
    if sender is None:
        x_a = np.vstack((x[:n], x[n+l:]))
        sender = c.send(x_a, identity, Direct(), vars(tape))
    wire = json.loads(audit.wire(data, sender))
    result = c.receive(wire, identity, geometry)
    pred = {}
    for arm in ("aligned", "identity", "wrong", "suppressed"):
        values = c.finite(result["predictions"][arm], (2,m,26))
        left, right = (row[order.argsort()] for row,order in zip(values,orders,strict=True))
        c.check(abs(left-right).max() < 1e-7, "order dependence")
        pred[arm] = left
    pred["shift"] = np.roll(pred["aligned"], 1, 0)
    return pred


def evaluate(pred, data, secret):
    x, y, _ = data
    n, l, m = c.SPLIT
    train = c.targets(x[n:n+l], y[n:n+l])
    images = c.targets(x[-m:], y[-m:])[:,10:]
    query = audit.draw(secret, b"contrasts").random((m,16)).argsort(1)
    signs = np.where(query < 8, 1., -1.)
    values = (images*signs).sum(1)
    norm = np.sum((values-signs @ train[:,10:].mean(0))**2)
    scores = {}
    for name, z in pred.items():
        classes = z[:,:10].argmax(1)
        errors = (values[:,None]-signs @ z[:,10:].T)**2
        scores[name] = dict(hits=int((classes == y[-m:]).sum()), skill=float(1-np.trace(errors)/norm))
        if name == "aligned":
            condition = within_digit.conditional(errors, y[-m:])
            hit = (classes == y[-m:])
            matrix = errors
    rng = np.random.default_rng(554929)
    chosen = pred["aligned"][:,:10].argmax(1)
    h = r = 1
    for _ in range(9999):
        p = rng.permutation(m)
        h += int((chosen[p] == y[-m:]).sum() >= hit.sum())
        r += int(matrix[np.arange(m),p].sum() <= condition["sse"]+1e-12)
    main = scores["aligned"]
    negative = [v for name,v in scores.items() if name != "aligned"]
    passed = (main["hits"] >= 52 and main["hits"]-max(a["hits"] for a in negative) >= .20*m
              and main["skill"] >= .12 and main["skill"]-max(a["skill"] for a in negative) >= .10
              and h <= 50 and r <= 50)
    return dict(arms=scores, conditional=condition, permutation=[h/10000,r/10000],
                joint=bool(passed)), hit


def run(path):
    key = bytes.fromhex(json.loads(audit.artifact("opening").read_bytes())["seed"])
    data = audit.design(path, key)
    observed, seal = audit.recover(data)
    c.check(seal == json.loads(audit.artifact("seal").read_bytes()), "unbound responses")
    original = observed["aligned"][:,:10].argmax(1) == data[1][-c.SPLIT[2]:]
    out = {}
    for name, source in (("qwen_linear", json.loads(audit.artifact("sender").read_bytes())),
                         ("linear_linear", None)):
        out[name], hits = evaluate(solve(data,source), data, key)
        out[name]["neural_minus_control"] = uncertainty.discordance(original, hits)
    return out


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), indent=2, sort_keys=True, allow_nan=False))
