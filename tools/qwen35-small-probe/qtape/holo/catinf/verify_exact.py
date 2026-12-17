#!/usr/bin/env python3
"""Offline verifier for exact_replay.c stdout against lab reference JSON."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from pathlib import Path

FRAME_BYTES = 4096
FRAME_COUNT = 50
TOTAL_BYTES = FRAME_COUNT * FRAME_BYTES
FLOAT_COUNT = FRAME_BYTES // 4
FRAME_FORMAT = f"<{FLOAT_COUNT}f"
DEFAULT_REFERENCE = "lab/neo-loop-189-live.json"


def emit(payload: dict) -> None:
    sys.stdout.write(
        json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    )


def normalise_hashes(value) -> list[str]:
    if isinstance(value, str):
        value = value.split()
    if not isinstance(value, list):
        raise ValueError("reference must be a list of SHA-256 strings")

    hashes: list[str] = []
    for item in value:
        if isinstance(item, str):
            digest = item
        elif isinstance(item, dict):
            digest = None
            for key in ("sha256", "hash", "digest"):
                candidate = item.get(key)
                if isinstance(candidate, str):
                    digest = candidate
                    break
            if digest is None:
                raise ValueError("reference entry lacks a SHA-256 string")
        else:
            raise ValueError("reference must contain SHA-256 strings")

        digest = digest.strip()
        if not digest:
            raise ValueError("reference contains an empty SHA-256 string")
        hashes.append(digest.lower())
    return hashes


def normalise_hex(value) -> str:
    if isinstance(value, list):
        if len(value) != 1:
            raise ValueError("reference_final must be one hex string")
        value = value[0]
    if not isinstance(value, str):
        raise ValueError("reference_final must be a hex string")

    text = "".join(value.split()).lower()
    if text.startswith("0x"):
        text = text[2:]
    if not text:
        raise ValueError("reference_final is empty")
    return text


def find_nonfinite(raw: bytes):
    for frame in range(FRAME_COUNT):
        offset = frame * FRAME_BYTES
        for word, value in enumerate(struct.unpack_from(FRAME_FORMAT, raw, offset)):
            if not math.isfinite(value):
                bits = struct.unpack_from("<I", raw, offset + 4 * word)[0]
                return {
                    "frame": frame,
                    "word": word,
                    "bits": f"0x{bits:08x}",
                }
    return None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify exact_replay.c raw stdout against reference JSON."
    )
    parser.add_argument("raw", help="raw stdout file from exact_replay.c")
    parser.add_argument(
        "lab",
        nargs="?",
        default=DEFAULT_REFERENCE,
        help=f"reference JSON path (default: {DEFAULT_REFERENCE})",
    )
    args = parser.parse_args(argv)

    try:
        raw = Path(args.raw).read_bytes()
    except OSError as exc:
        emit({"ok": False, "error": f"raw read failed: {exc}"})
        return 1

    if len(raw) != TOTAL_BYTES:
        emit(
            {
                "ok": False,
                "error": "raw length mismatch",
                "bytes": len(raw),
                "expected_bytes": TOTAL_BYTES,
                "frames": FRAME_COUNT,
            }
        )
        return 1

    bad = find_nonfinite(raw)
    if bad is not None:
        emit(
            {
                "ok": False,
                "error": "nonfinite float32",
                "finite": False,
                "bytes": len(raw),
                "frames": FRAME_COUNT,
                **bad,
            }
        )
        return 1

    try:
        with Path(args.lab).open("r", encoding="utf-8") as handle:
            doc = json.load(handle)
        if not isinstance(doc, dict):
            raise ValueError("reference JSON must be an object")
        if "reference" not in doc:
            raise ValueError("reference JSON is missing 'reference'")
        if "reference_final" not in doc:
            raise ValueError("reference JSON is missing 'reference_final'")
        reference_hashes = normalise_hashes(doc["reference"])
        reference_final = normalise_hex(doc["reference_final"])
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        emit({"ok": False, "error": f"reference JSON failed: {exc}"})
        return 1

    digests = [
        hashlib.sha256(raw[offset : offset + FRAME_BYTES]).hexdigest()
        for offset in range(0, TOTAL_BYTES, FRAME_BYTES)
    ]
    final_bytes = raw[-FRAME_BYTES:]
    final_hex = final_bytes.hex()

    count_match = len(reference_hashes) == len(digests)
    mismatched_frames = [
        frame
        for frame, (actual, expected) in enumerate(zip(digests, reference_hashes))
        if actual != expected
    ]
    sha256_match = count_match and not mismatched_frames
    final_match = final_hex == reference_final
    ok = sha256_match and final_match

    emit(
        {
            "ok": ok,
            "bytes": len(raw),
            "frame_bytes": FRAME_BYTES,
            "frames": FRAME_COUNT,
            "finite": True,
            "sha256_match": sha256_match,
            "sha256_count": len(digests),
            "reference_count": len(reference_hashes),
            "count_match": count_match,
            "mismatch_frames": mismatched_frames,
            "final_match": final_match,
            "final_sha256": hashlib.sha256(final_bytes).hexdigest(),
        }
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
