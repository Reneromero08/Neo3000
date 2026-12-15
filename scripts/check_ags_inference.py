"""Offline checks for the AGS inference map. No model, AGS imports, VM or network."""
import argparse
import ast
import hashlib
import inspect
from itertools import permutations, product
import json
from pathlib import Path
import textwrap
from types import SimpleNamespace

import numpy as np


X16 = Path("CAT_CAS/3_physics_complexity/16_catalytic_27b_inference")
FFI = Path("EIGEN_HOLO/eigen_buddy/core/rust_ffi/src/lib.rs")
WALL = Path("CAT_CAS/active/birth_of_a_compass/neon_compass_aids/knowability_bridge")
RANK = Path("EIGEN_HOLO/holo/analysis/qwen_05b_rank128.json")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pinned(root, path, expected):
    file = (root / path).resolve(strict=True)
    require(file == root / path, f"unexpected link in {path}")
    raw = file.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected, f"recheck changed source {path}")
    return raw


# Mirror just the consumer. Match the AST against the external source
# before testing. Nothing from the Lab is imported or executed.
def consumer(self, result, HIDDEN_DIM):
    if "working_region" in result:
        self.tape[:len(result["working_region"])] = bytearray(result["working_region"])
    next_token = result["generated_token"]
    if self._real_embedding_np is not None:
        hidden_bytes = bytes(self.tape[:HIDDEN_DIM])
        hidden = np.frombuffer(hidden_bytes, dtype=np.uint8).astype(np.float32)
        logits = self._real_embedding_np @ hidden
        head_token = int(np.argmax(logits))
        next_token = head_token
    return next_token


def check_head(root):
    """Vary all three possible sources of the token independently."""
    pinned(root, FFI, "490e3f88e3a48c9d0c82c8622bd7d0d2cad4cce2450cebfc0cb27c5b8d415c37")
    path = X16 / "experiment.py"
    code = pinned(root, path, "fd96e046f23386e35467ba390ed8588d880aa1b628e0fe40e628a073c7fc9a42")
    source = textwrap.dedent("".join(code.decode().splitlines(keepends=True)[382:393]))
    function = ast.parse(inspect.getsource(consumer)).body[0]
    expected = ast.Module(body=function.body[:-1], type_ignores=[])
    require(ast.dump(ast.parse(source)) == ast.dump(expected), "head consumer drift")
    size = 896
    table = np.eye(2, size, dtype=np.float32)
    counts = {"table_follows_region": 0, "fallback_follows_generated_token": 0}
    for enabled, region_id, hidden_id, token in product(range(2), repeat=4):
        region = bytearray(size * 8)
        region[region_id] = 7
        saved = np.zeros(2 * size, dtype="<f4")
        saved[hidden_id] = 1.0
        result = dict(working_region=region, hidden_state=saved.tobytes(), generated_token=token)
        state = SimpleNamespace(tape=bytearray(len(region)), _real_embedding_np=table if enabled else None)
        require(consumer(state, result, size) == (region_id if enabled else token), "unexpected dependency")
        require(int(np.argmax(table @ saved[:size])) == hidden_id, "degenerate hidden control")
        counts["table_follows_region" if enabled else "fallback_follows_generated_token"] += 1
    return counts


def check_rank(root):
    data = json.loads(pinned(root, RANK, "b80cd938c39cb9f917766857209be06aa0b0cd976af002251887c686f7785842"))
    col = data["columns"].index("extended_correct")
    correct = {name: data["metrics"]["variants"][name][col]
               for name in ("original", "compressed", "autotuned", "mtp")}
    require(data["rank"] == 128 and data["targets"]["extended"] == 494
            and correct == dict(original=192, compressed=0, autotuned=0, mtp=0), "rank-128 record drift")
    return {"total": 494, "correct": correct}


def check_catvm(root):
    """Reconstruct the linear map from the stage definitions, without the simulator."""
    report = Path("EIGEN_HOLO/eigen_buddy/benchmarks/frontier_r1_r2_r5/catvm_diff_results.json")
    data = json.loads(pinned(root, report, "52cc718fd4327a79a5fd91306c6202d9be99a99eb455e25f8dbcb26a1f508cce"))
    base = Path("CAT_CAS/primitives/p02_phase_algebra/milestones/catvm")
    for name in ("protocol", "service"):
        pinned(root, base / f"catvm_s3_relation_{name}.py", data[f"catvm_{name}_sha256"])
    require((data["family"], data["depth"], data["stages_per_arm"]) == (1, 64, 256), "CATVM shape")
    group = list(permutations(range(3)))
    identity = np.eye(12, dtype=np.int64)
    transform = identity.copy()
    inverse = identity.copy()
    field = 103

    def phase(e):
        return pow(57, e % 6, field)

    # Each gate adds a linear function of the other six cells. Build
    # convolution by multiplying permutation pairs, not by reading the
    # service's residual lookup. Each off-diagonal block squares to zero.
    for index in range(64):
        for kind, offset in enumerate((1, 2, 4, 5), 1):
            scale = phase((offset + 1) * index + offset + 1)
            public = [phase((kind + 1) * index + (2 * kind + 1) * i + i*i + 1) for i in range(6)]
            delta = np.zeros_like(identity)
            if kind % 2:
                for a, b in product(range(6), repeat=2):
                    row = group.index(tuple(group[a][j] for j in group[b]))
                    src, weight = (a, b) if kind == 1 else (b, a)
                    delta[6 + row, src] += scale * public[weight]
            else:
                delta[:6, 6:] = scale * np.diag(public)
            transform = ((identity + delta) @ transform) % field
            inverse = (inverse @ (identity - delta)) % field
    require(np.array_equal((inverse @ transform) % field, identity), "CATVM inverse failed")
    readout = np.array([0]*6 + [phase(1 + 2*i + i*i) for i in range(6)])
    # For linear R, R(x + e0) - R(x) = R(e0) for every dirty x.
    coefficient = int((readout @ transform)[0]) % field
    signed = (coefficient + 51) % field - 51
    require(signed != 0 and (signed, -signed) ==
            (data["differential_pos_scalar"], data["differential_neg_scalar"]), "CATVM sign mismatch")
    return {"positive_offset": signed, "negative_offset": -signed, "inverse_mod_103": True}


def check_v9(root):
    """Check recorded links, not a replay or a proof of capsule authenticity."""
    data = json.loads(pinned(root, WALL / "unite_4pillars_grand_v9_results.json",
                             "a585cc7e97d66b5ed2cebcf4db5a6b90829b29ebc41be1757fee08be48821f08"))
    lineage = data["native_holocap9_cryptographic_lineage"]
    last = lineage["gen0_genesis_sha256"]
    solved = {}
    for i, key in enumerate(("boot1_op38_gen0_genesis_n1024", "boot2_op38_gen1_inherit_n4096_64x",
                             "boot3_op38_gen2_inherit_n8192_128x"), 1):
        boot = data[key]
        require(boot["parent_seal_sha256"] == last and boot["out_generation"] == i
                and boot["in_generation"] == i - 1 and boot["nk_skip_uncompute_detected"],
                f"boot {i} parent or inverse control")
        last = lineage[f"gen{i}_minted_by_boot{i}_sha256"]
        require(boot["out_seal_sha256"] == last and lineage[f"cap_gen{i}_bytes"] == 180,
                f"boot {i} output link")
        full = boot["full_holo"]
        require(full["pos_solved"] == sum(full["per_family"].values())
                and full["pos_total"] == 16 and full["neg_fp"] == 0, f"boot {i} family counts")
        solved[boot["eval_n"]] = full["pos_solved"]
    tamper = data["boot4_op38_1bit_tamper_kill_test"]
    require(tamper["graphs_run"] == 0 and tamper["tamper_rejected"]
            and not tamper["parent_seal_verified"] and tamper["tape_restored_exact"], "tamper control")
    return {"graph_positive_cases_per_size": 16, "solved": solved, "tamper_rejected": True}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("lab", type=Path, help="path to the AGS THOUGHT/LAB directory")
    cli.add_argument("--head-only", action="store_true", help="run just the synthetic Experiment 16 check")
    args = cli.parse_args()
    root = args.lab.resolve(strict=True)
    report = {"synthetic_consumer": check_head(root)}
    if not args.head_only:
        report.update(catvm_matrix=check_catvm(root), qwen25_record=check_rank(root), v9_record=check_v9(root))
    print(json.dumps(report, indent=2))
