"""Requirement-sensitivity experiment (design §10). Owner: Heet.

Each ticket is solved in its own blind run. Labels describe what was observed,
never why: "both patches produced the same outcome on the distinguishing case".
"""
from __future__ import annotations

import dataclasses

from factory import adapter_click, sandbox, worker
from factory.evaluate.solver import blind_solve
from factory.gates_basic import parse_test_name
from factory.schema import Pair, TestRun
from factory.validate import expect, search

SIDES = ("A", "B")
TWIN = {"A": "B", "B": "A"}


def _solver_patch(pair: Pair, side: str, model: str) -> str:
    out = adapter_click._runs() / pair.seed.pair_id / "patches" / "solver" / f"{model}_{side}.patch"
    return str(out) if out.exists() else blind_solve(pair.tickets[side], pair.pin, model, out).path


def _passes(run: TestRun) -> bool:
    return bool(run.passed) and not run.failed


def _satisfies(pair: Pair, side: str, outcome) -> bool:
    pivot = pair.contracts[side].pivot().id
    asserts = [a for a in pair.expectations.get(side, []) if a.requirement_id == pivot]
    return bool(asserts) and all(ok for _, ok in expect.check(asserts, outcome))


def score_pair(pair: Pair, model: str) -> dict:
    patches = {s: _solver_patch(pair, s, model) for s in SIDES}
    grade = {(p, g): sandbox.run_tests(pair.pin, [patches[p]], [pair.graders[g]], pair_id=pair.seed.pair_id)
             for p in SIDES for g in SIDES}
    pivot = {s: pair.contracts[s].pivot().id for s in SIDES}
    shared_failures = {s: sorted(t for t in grade[s, s].failed if pivot[s] not in parse_test_name(t)[1])
                       for s in SIDES}
    row: dict = {"pair_id": pair.seed.pair_id, "patches": patches, "shared_failures": shared_failures}
    if any(shared_failures.values()):
        return {**row, "label": "shared_fail"}
    if any(_passes(grade[s, "A"]) and _passes(grade[s, "B"]) for s in SIDES):
        return {**row, "label": "both_pass", "note": "investigate graders"}

    probe = pair.contracts["A"].probe
    out = {s: worker.fresh_call(pair.pin, patches[s], pair.contracts[s].demo_app, probe) for s in SIDES}
    meets = {s: {t: _satisfies(pair, t, out[s]) for t in SIDES} for s in SIDES}
    row.update(probe=dataclasses.asdict(probe), outcomes={s: dataclasses.asdict(o) for s, o in out.items()},
               pivot_pass={s: meets[s][s] and not meets[s][TWIN[s]] for s in SIDES})
    if search.same_outcome(out["A"], out["B"]):
        matches = [t for t in SIDES if meets["A"][t]]
        return {**row, "label": "same_outcome", "matches_ticket": matches[0] if matches else "neither"}
    diagonal = all(_passes(grade[s, s]) and not _passes(grade[s, TWIN[s]]) for s in SIDES)
    return {**row, "label": "diagonal" if diagonal else "pivot_miss"}


def sensitivity(pairs: list[Pair], model: str) -> dict:
    """Per-pair labels and per-model rates: shared-pass, pivot-pass, same-outcome."""
    rows = [score_pair(p, model) for p in pairs]
    scored = [r for r in rows if r["label"] != "shared_fail"]
    probed = [r for r in scored if "pivot_pass" in r]
    rate = lambda n, d: round(n / d, 3) if d else None  # noqa: E731
    return {
        "model": model,
        "pairs": rows,
        "excluded_shared_fail": [r["pair_id"] for r in rows if r["label"] == "shared_fail"],
        "rates": {
            "shared_pass": rate(len(scored), len(rows)),
            "pivot_pass": rate(sum(sum(r["pivot_pass"].values()) for r in probed), 2 * len(probed)),
            "same_outcome": rate(sum(r["label"] == "same_outcome" for r in scored), len(scored)),
        },
    }


if __name__ == "__main__":  # python -m factory.evaluate.sensitivity <model> [pair_id ...]
    import json
    import sys

    from factory.schema import load

    model, ids = sys.argv[1], sys.argv[2:]
    root = adapter_click._runs()
    found = [load(Pair, root / i / "pair.json") for i in ids] or [
        p for p in (load(Pair, f) for f in sorted(root.glob("*/pair.json"))) if p.status == "accepted"]
    out = root / f"sensitivity_{model.replace('/', '_')}.json"  # Groq ids contain "/"
    out.write_text(json.dumps(sensitivity(found, model), indent=2, default=str))
    print(out)
