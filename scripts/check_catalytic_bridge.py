"""Replay Neo's saved two-link panel on the offline symbolic bridge."""

import hashlib
import json
import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from itertools import permutations
from pathlib import Path

from catalytic_bridge import Meter, Relations


LAB = Path(__file__).resolve().parents[1] / "lab"
PANEL = "disjoint-full-hybrid-capability-panel-v1"
PANEL_SHA = "120d4c96c3bc2d8f81d9de2442c7552335cbdc6f0ed82d6761faa43098de0ec8"
RESULT_SHA = "a92b4b6ce64d03619be398ec4b9e3bdd67ebd4ef8f970a6fee87bd261af2dffb"
LINKS = {
    "F": re.compile(r"Item ([A-Z]) maps to vault ([J-M])\."),
    "G": re.compile(r"Vault ([J-M]) has code ([A-D])\."),
}


def verified_json(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"unexpected bytes in {path.name}")
    return json.loads(data)


@dataclass(frozen=True)
class Link:
    """CAT_CHAT-style symbol and bounded character slice, bound to one section."""

    symbol: str
    start: int
    stop: int
    section_sha256: str

    def resolve(self, text):
        if hashlib.sha256(text.encode()).hexdigest() != self.section_sha256:
            raise ValueError("stale section")
        if not 0 <= self.start < self.stop <= len(text) or self.stop - self.start > 64:
            raise ValueError("invalid link bounds")
        kind = self.symbol[1:2]
        if kind not in LINKS:
            raise ValueError("invalid symbol")
        match = LINKS[kind].fullmatch(text[self.start:self.stop])
        if not match or self.symbol != f"@{kind}/{match[1]}":
            raise ValueError("symbol and slice disagree")
        return match[2]


def index_section(kind, text):
    """Index exactly the four explicit relations. Refuse partial parses."""
    if not text.startswith(f"{kind}: ") or kind not in LINKS:
        raise ValueError("wrong relation type")
    digest = hashlib.sha256(text.encode()).hexdigest()
    links = {}
    pos = 3
    for i in range(4):
        match = LINKS[kind].match(text, pos)
        if not match or match[1] in links:
            raise ValueError("missing or duplicate link")
        links[match[1]] = Link(f"@{kind}/{match[1]}", pos, match.end(), digest)
        if text[match.end():match.end() + 1] != (" " if i < 3 else "\n"):
            raise ValueError("wrong link delimiter")
        pos = match.end() + 1
    if pos != len(text):
        raise ValueError("trailing source content")
    return links


def compile_source(module_f, module_g):
    """Compile before any question is visible. No answer, task ID or model input."""
    items = index_section("F", module_f)
    vaults = index_section("G", module_g)
    names = tuple(sorted(items))
    f = tuple("JKLM".index(items[x].resolve(module_f)) for x in names)
    g = tuple("ABCD".index(vaults[x].resolve(module_g)) for x in "JKLM")
    return names, Relations(f, g)


def decision_classes():
    """Independent reference using direct composition over every public update.

    Current answers identify G after F. Answers after replacing G by identity
    identify F. Together they also determine G because F is a permutation.
    Replacing G before *any* question would instead erase the old G.
    """
    tables = tuple(permutations(range(4)))
    present, future, joint = set(), set(), set()
    for f in tables:
        after = tuple(tuple(k[v] for v in f) for k in tables)
        future.add(after)
        for g in tables:
            now = tuple(g[v] for v in f)
            present.add(now)
            joint.add((now, after))
    return {"current": len(present), "replacement_only": len(future),
            "current_and_replacement": len(joint)}


def cached_check(tasks):
    """Separate, current-only baseline. Rebuild the four answers on each source."""
    setup = Meter()
    writes = reads = 0
    for task in tasks:
        source = task["source"]
        names, state = compile_source(source["module_f"], source["module_g"])
        cache = tuple(state.direct(x, meter=setup) for x in range(4))
        writes += len(cache)
        for question in task["queries"]:
            x = query_index(names, question)
            for _ in range(4):
                value = cache[x]
                reads += 1
                if "ABCD"[value] != question["expected"]:
                    raise RuntimeError("cached decision mismatch")
    return {"setup": asdict(setup), "cache_writes": writes, "cache_reads": reads}


def query_index(names, question):
    return names.index(re.search(r"Item ([A-Z]) through", question["suffix"])[1])


def panel_check():
    tasks = verified_json(LAB / f"{PANEL}.json", PANEL_SHA)["tasks"]
    saved = verified_json(LAB / f"{PANEL}-result.json", RESULT_SHA)["metrics_after"]["tasks"]
    direct, relay = Meter(), Meter()
    trials = queries = 0
    disabled_correct = {"F": 0, "G": 0}
    visible = defaultdict(Counter)
    tape = bytearray(1)
    for task in tasks:
        source = task["source"]
        names, state = compile_source(source["module_f"], source["module_g"])
        controls = {"F": Relations((0,) * 4, state.g), "G": Relations(state.f, (0,) * 4)}
        for i, question in enumerate(task["queries"]):
            x = query_index(names, question)
            queries += 1
            for seed in range(4):
                tape[0] = 0xAC | seed
                before = hashlib.sha256(tape).digest()
                result = state.borrow(x, tape, meter=relay)
                if hashlib.sha256(tape).digest() != before:
                    raise RuntimeError("borrowed byte changed")
                expected = question["expected"]
                if not (result == state.direct(x, meter=direct)
                        and "ABCD"[result] == expected == saved[task["id"]]["answers"][i]):
                    raise RuntimeError("decision mismatch")
                for name, control in controls.items():
                    disabled_correct[name] += control.borrow(x, tape) == result
                    if hashlib.sha256(tape).digest() != before:
                        raise RuntimeError("control changed the borrowed byte")
                trials += 1
            # Group by every visible input except F. Even a memorized best
            # answer per group must lose on conflicting identical questions.
            visible[(source["prefix"], source["module_g"], source["closure"],
                     question["suffix"])][expected] += 1
    return {
        "scope": "offline_classical_calibration",
        "source": PANEL,
        "sources": len(tasks),
        "questions": queries,
        "correct_and_restored": trials,
        "disabled_correct": disabled_correct,
        "best_without_f": sum(max(counts.values()) for counts in visible.values()),
        "permutation_classes": decision_classes(),
        "logical_accesses": {
            "direct": asdict(direct), "relay": asdict(relay), "cached": cached_check(tasks),
        },
        "model_calls": 0,
        "physical_memory_measured": False,
    }


if __name__ == "__main__":
    print(json.dumps(panel_check(), indent=2))
