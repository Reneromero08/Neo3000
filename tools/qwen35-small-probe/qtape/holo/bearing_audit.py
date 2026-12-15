"""Blind bearing replication. Commit output of 'seal' before opening the challenge."""
import json
from pathlib import Path
import sys

import numpy as np

import blind as b
import isolate as i
import replication as join
import uncertainty as stats

ROOT = Path(__file__).resolve().parents[4] / "lab"
CONTROLLER = "52672be0f2be5564cc67569425ca873bc0e634c3fc684c57bb325bc8301fa83d"
SEAL = ROOT / (i.STUDY + "-seal.json")
OPEN = ROOT / (i.STUDY + "-opening.json")


def load(secret):
    hashes, observations = {}, []
    for role in ("sender", "receiver"):
        path = ROOT / f"{i.STUDY}-{role}.json"
        d = join.read(path, role, CONTROLLER)
        hashes[role] = i.sha(path.read_bytes())
        observations.append(d)
    sender, receiver = observations
    reference = json.loads((ROOT/"neo-holo-compass-20261215.json").read_bytes())
    for field in ("guest", "codec", "archive", "qkv", "worker"):
        i.require(sender[field] == receiver[field] == reference[field], "changed "+field)
    i.require(i.sha(join.encode(sender["anchors"])) == reference["sender"]["anchors"], "A frame")
    records = join.rejoin(secret, sender, receiver)
    bundle = dict(id=i.STUDY, commitment=b.commit(secret), inputs=receiver["inputs"],
                  hashes=hashes, seal=b.seal(records), controller=CONTROLLER)
    return bundle, sender, records


def summarize(secret):
    published = json.loads(SEAL.read_bytes())
    bundle, sender, records = load(secret)
    i.require(bundle == published, "changed response")
    result = b.grade_arms(records, published["seal"], secret, i.COMMITMENT, sender["on"], sender["off"])
    # Alternative scoring formulation. Rotate Cartesian vectors, then use atan2.
    g, h = (b.directions(secret, key) for key in (b"goal", b"heading"))
    truth = np.arctan2(g[:, 1], g[:, 0]) - np.arctan2(h[:, 1], h[:, 0])
    errors = {}
    turns = np.arange(8)*np.pi/4
    for name, record in records.items():
        x, y = np.asarray(record["views"]).transpose(2, 0, 1)
        horizontal = (x*np.cos(turns)-y*np.sin(turns)).mean(1)
        vertical = (x*np.sin(turns)+y*np.cos(turns)).mean(1)
        for label, a, c in (("averaged", horizontal, vertical), ("single", x[:, 0], y[:, 0])):
            i.require(np.min(np.hypot(a, c)) > 1e-9, "degenerate action")
            d = np.arctan2(c, a)-truth
            err = np.abs(np.rad2deg((d+np.pi) % (2*np.pi)-np.pi))
            metric = result["arms"][name][label]
            count = int((err <= 22.5).sum())
            i.require(count == metric["within_22_5"] and
                      abs(err.mean()-metric["degrees"]) < 1e-8 and
                      abs(np.cos(d).mean()-metric["cosine"]) < 1e-12, "score mismatch")
            metric["interval"] = stats.exact_interval(count, len(err))
            if label == "averaged":
                errors[name] = err
            elif name == "aligned":
                errors["single"] = err
    primary = errors.pop("aligned")
    result["paired"] = {
        name: dict(error_difference=stats.paired(primary-other),
                   hit_comparison=stats.discordance(primary <= 22.5, other <= 22.5))
        for name, other in errors.items()}
    return result


def main(argv):
    if len(argv) == 2 and argv[0] == "seal":
        # This operation has no score computation.
        return load(Path(argv[1]).read_bytes())[0]
    if argv == ["verify"]:
        opening = json.loads(OPEN.read_bytes())
        result = summarize(bytes.fromhex(opening["seed"]))
        i.require(opening["result"] == result, "published grade")
        return result
    if len(argv) == 2 and argv[0] == "open":
        secret = Path(argv[1]).read_bytes()
        return dict(seed=secret.hex(), result=summarize(secret))
    raise SystemExit("seal KEY | open KEY | verify")


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1:]), sort_keys=True, indent=2, allow_nan=False))
