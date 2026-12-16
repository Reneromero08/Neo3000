"""After opening OP166, test conventional lookup strategies on the spent trace."""
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import judge
from judge import check, checkwire, d, ev, p


def neighborhood(witness, camera):
    delta = witness.astype(np.int64) - checkwire.q14(camera)
    return np.flatnonzero((delta * delta).sum(1) <= 1655**2)


def execute(clean, cue, tables, lookup=None):
    """Always read the latest table. No intended rows or answers on this path."""
    witness = checkwire.q14(clean)
    keys = None if lookup is None else np.stack([lookup(k) for k in clean]).astype(np.int64)
    # A move-to-front list. A packed implementation can shift elements in place.
    # The order IS the recency metadata. The decision is checked anew on every hit.
    recent = {}
    status = np.full((5, 3, 8), 5, np.uint8)
    reply = np.zeros((5, 3, 8, 16), '<i4')
    choice = np.full_like(status, -1, dtype=np.int16)
    misses = [0] * 5
    for edit, table in enumerate(tables):
        live = np.ones(8, dtype=bool)
        actions = np.tile(np.arange(16), (8, 1))
        x = cue
        for hop in range(3):
            for i in np.flatnonzero(live):
                q = x[i]
                valid = neighborhood(witness, q)
                if lookup is not None:
                    b = q.tobytes()
                    if b in recent:
                        a = recent.pop(b)
                    else:
                        misses[edit] += 1
                        a = int(((keys - lookup(q)) ** 2).sum(1).argmin())
                        if len(recent) == 24:
                            recent.pop(next(iter(recent)))
                    recent[b] = a
                    check(len(recent) <= 24, "LRU capacity")
                else:
                    a = int(valid[0]) if len(valid) == 1 else -1
                code = 1 if len(valid) == 0 else 2 if len(valid) > 1 else 3 if a != valid[0] else 0
                choice[edit, hop, i] = a
                status[edit, hop, i] = code
                if code:
                    live[i] = False
                    continue
                row = table[a]
                actions[i] = actions[i, row[16:]]
                reply[edit, hop, i] = row[actions[i]] if hop == 2 else row[:16]
            x = reply[edit, hop]
    return dict(choice=choice, status=status, reply=reply), misses


def audit():
    opening = ev.read(d.file("opening.json"))
    ev.seal(opening["seal"])
    rec, banks, pads = ev.verify()
    raw, labels = d.sample(bytes.fromhex(opening["key"]))
    check(d.design(bytes.fromhex(opening["key"]), raw, pads) == ev.read(d.file("design.json")), "draw")
    taps, traffic = checkwire.replay(raw, rec, banks, pads)
    rows = p.split(raw)
    registered = ev.read(d.file("results.json"))
    check(dict(seal=opening["seal"], **judge.assess(rows, labels, rec, banks, taps, traffic)) == registered,
          "archived decision")
    current = judge.trials(taps)
    # Replay-only model oracle. Charge every miss and every enrollment separately.
    trace = banks["trace"]
    encoder = dict(zip(map(bytes, trace["x"]), checkwire.key(trace["j"]), strict=True))
    misses = np.zeros(5, int)
    hits_changed = np.zeros(4, int)
    hits_action = np.zeros(4, int)
    targets, routes, _, _ = judge.intent(rows, labels)
    images = np.rint(targets[:, :4] * 2**24).astype('<i4')
    coverage = np.zeros(5, int)
    pure_wrong = 0
    for n, (k, cue, _, tables, *_) in enumerate(rows):
        alternate, cost = execute(k, cue, tables, lambda q: encoder[q.tobytes()])
        misses += cost
        for tag, values in alternate.items():
            check(np.array_equal(values, current[tag][n, :5]), "LRU mismatch " + tag)
        for edit in range(1, 5):
            mask = current["need"][n, 5 + edit, :, None] & (1 << np.arange(8))
            hit = (mask == 0) & (alternate["status"][edit] == 0)
            slot = alternate["choice"][edit][hit]
            changed = tables[edit, slot] != tables[edit - 1, slot]
            hits_changed[edit - 1] += changed[:, :16].any(1).sum()
            hits_action[edit - 1] += changed[:, 16:].any(1).sum()
        pure, _ = execute(k, cue, tables)
        admitted = pure["status"] == 0
        pure_wrong += int(((pure["choice"] != routes[n]) & admitted).sum())
        coverage += admitted[:, -1].sum(1)
        ok = admitted[:4, -1]
        check(np.array_equal(pure["reply"][:4, -1][ok], images[n][ok]), "Q14-only endpoint")
    terminal = registered["work"]["fresh"]["terminal"]
    return dict(source=ev.sha(d.file("results.json").read_bytes()), post_opening=True,
                LRU_misses=misses.tolist(), LRU_matched_words=registered["matched_words"],
                LRU_positions=1024 + int(misses.sum()) + sum(terminal),
                LRU_cache_packed_bytes=24 * 65, terminal=terminal,
                Q14_only_complete=coverage.tolist(), Q14_wrong=pure_wrong,
                OP166_hit_changed_record_image=hits_changed.tolist(),
                OP166_hit_changed_record_action=hits_action.tolist())


if __name__ == "__main__":
    result = audit()
    dest = d.file("compact.json")
    if dest.exists():
        check(ev.read(dest) == result, "changed controls")
    else:
        d.store(dest, result)
    print(json.dumps(result))
