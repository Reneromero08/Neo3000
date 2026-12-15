"""Final holdout. No labels for test items in either wire. Keep the old splits fixed."""
from contextlib import contextmanager
import gzip
import io
import json
from pathlib import Path
import sys

import numpy as np

import all_contrasts
import cross_audit as previous
import image_audit as first
import image_channel as c
import linear_control
import minilm
import uncertainty
import within_digit

DOMAIN = previous.DOMAIN+b"confirm\0"
SPLIT = (512,768,261)


@contextmanager
def final_size():
    # Standalone single-threaded coordinator. Scope the old pure wire helpers
    # to a different number of rows. Nothing in a historical record is edited.
    prior = c.SPLIT
    try:
        c.SPLIT = SPLIT
        yield
    finally:
        c.SPLIT = prior


def design(path, secret):
    old = bytes.fromhex(previous.read(first.artifact("opening"))["seed"])
    later = bytes.fromhex(previous.read(previous.artifact("opening"))["seed"])
    a = first.design(path,old)
    b = previous.design(path,later)
    used = set(map(bytes,np.vstack((a[0],b[0][-128:]))))
    all_rows = np.loadtxt(io.BytesIO(gzip.decompress(Path(path).read_bytes())),delimiter=",",dtype=np.uint8)
    rest = np.stack([row for row in all_rows if bytes(row[:64]) not in used])
    n,l,m = SPLIT
    c.check(len(used)==1536 and len(rest)==m, "exhaustion")
    selected = rest[first.draw(secret,b"selection").permutation(m)]
    order = first.draw(secret,b"present").permutation(m)
    cycle = first.draw(secret,b"cycle").permutation(m)
    second = order.copy()
    second[cycle] = order[np.roll(cycle,1)]
    c.check(np.all(order!=second),"fixed slot")
    return (np.vstack((a[0][:n+l],selected[:,:64])),np.r_[a[1][:n+l],selected[:,64]],
            np.stack([order,second]))
