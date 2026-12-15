"""Build and cross-check manuscript tables against the archived vectors."""
from hashlib import sha256
import json

import relay_analysis as a

ROOT = a.LAB.parent
REPORT = ROOT / "NEO_RELAY.md"


def table(header, rows):
    def line(cells):
        return "| " + " | ".join(cells) + " |"
    return "\n".join([line(header), line(["---"]*len(header)), *map(line, rows)])


def tables(result):
    rows = []
    panel = result["compass"]
    for stage, key, name in (
        ("bearing", "aligned", "A / neural, single"),
        ("bearing", "analytic", "A / geometry"),
        ("compass", "single", "B / neural, single"),
        ("compass", "aligned", "B / neural, averaged"),
        ("compass", "analytic", "B / geometry"),
        ("compass", "without_qkv", "B / masked QKV"),
        ("compass", "suppressed", "B / writes off"),
        ("compass", "unaligned", "B / identity"),
        ("compass", "wrong_pairs", "B / wrong pairs"),
        ("compass", "shifted_messages", "B / shifted message"),
        ("compass", "shifted_heading", "B / shifted heading"),
        ("compass", "linear_input", "B / linear input"),
    ):
        m = result[stage]["metrics"][key]
        rows.append([name, str(m["within_22_5"])] + [
            f"{m[k]:.5f}" for k in ("cosine", "degrees", "worst", "mse")])
    yield table(["Panel / route", "Hits", "Cosine", "Mean °", "Worst °", "MSE"], rows)
    rows = []
    for i in range(8):
        rows.append([str(i), f"{45*(i+a.PANELS['compass'][0]):.3f}°", str(panel["single_hits"][i])] +
                    [f"{panel['per_goal'][k][i]:.3f}°" for k in
                     ("single", "aligned", "analytic", "without_qkv")])
    yield table(["Block", "Goal", "Raw hits", "Raw MAE", "Average", "Geometry", "Masked"], rows)
    rows = []
    for letter, name in zip("AB", a.PANELS, strict=True):
        alpha, beta, _ = a.PANELS[name]
        hits = result[name]["index_only"]["within_22_5"]
        rows.append([letter, f"{alpha:.3f}", f"{beta:.3f}", f"{45*(alpha-beta):+.3f}°", f"{hits}/64"])
    yield table(["Panel", "α", "β", "Constant signed target offset", "Position-only hits"], rows)
    d = result["retrieval"]
    rows = [[str(i), str(k), f"{d['errors'][i]:.3f}°", "Yes" if d["errors"][i] <= 22.5 else "No"]
            for i, k in enumerate(d["labels"])]
    yield table(["Panel B query", "Reference returned", "Bearing error", "At most 22.5°"], rows)


def check(text, data):
    for t in tables(data):
        if text.count(t) != 1:
            raise ValueError("missing or stale table " + t.splitlines()[0])
    with (a.LAB / "results.jsonl").open() as source:
        rows = [json.loads(line) for line in source if "neo-holo-" in line]
    for name in ("v12-weights", "embeddings", "bearing", "compass", "steer"):
        key = f"neo-holo-{name}-20261215"
        entry, = (r for r in rows if r["id"] == key)
        raw = (a.LAB / (key+".json")).read_bytes()
        digest = sha256(raw).hexdigest()
        if text.count(digest) != 1 or digest != entry["artifact_sha256"]:
            raise ValueError("missing or stale source digest " + name)
        if name == "v12-weights":
            size = entry["metrics_before"]["original_bytes"]
            archive = entry["metrics_after"]["archive_bytes"]
            for value in (f"{size:,}", f"{archive:,}", f"{size-archive:,}",
                          f"{100*(1-archive/size):.7f}%", entry["model_hash"], json.loads(raw)["archive"]):
                if value not in text:
                    raise ValueError("archive value differs from ledger " + value)


if __name__ == "__main__":
    check(REPORT.read_text(encoding="utf-8"), a.analyze())
    print("All four numbered tables, archive totals and five source digests match.")
