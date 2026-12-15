"""Compile only upstream Unicode character classes, never token IDs or text."""
from pathlib import Path
import hashlib
import re


def tables(out):
    data = (Path(__file__).resolve().parents[5]/"src/unicode-data.cpp").read_bytes()
    if hashlib.sha256(data).hexdigest() != "fc2e129501ac35fea93dcb49542946c3571bfe88046466c24f56bf654a43ae0f":
        raise ValueError("review Unicode ranges against the CPU tokenizer")
    def values(name):
        part = data.decode().split("unicode_"+name+" = {")[1].split("};")[0]
        return [int(x,16) for x in re.findall("0x[0-9A-Fa-f]+",part)]
    nums = values("ranges_flags")
    whitespace = set(values("set_whitespace"))
    ranges = dict(zip(nums[::2],nums[1::2],strict=True))
    starts = ranges.keys() | whitespace | {i+1 for i in whitespace}
    lines = ["static const unsigned classes[] = {"]
    last = -1
    for x in sorted(starts):
        if x in ranges:
            category = ranges[x]
        # number, letter/mark and white space
        bit = bool(category & 2) + 2*bool(category & 20) + 4*(x in whitespace)
        if bit != last:
            lines.append(f"0x{x*8+bit:x},")
            last = bit
    lines.append("};")
    header = out/"classes.h"
    header.write_text("\n".join(lines)+"\n")
    return header
