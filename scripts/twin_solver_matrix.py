"""The twin experiment with real solvers: does a model follow the one sentence that changed?

Each solver writes a patch from one ticket only (the shipped instruction.md and the base
repo; never the twin, the reference or the tests). Every patch is then graded against BOTH
twins' shipped feature tests in Docker. A solver that follows its ticket passes its own
tests and fails the twin's on the changed rule.

    .venv/bin/python scripts/twin_solver_matrix.py groq gemini [--out report/twin_solver_matrix.md]

Solvers are routes in factory/llm.py: `gemini` is the default provider (FACTORY_MODEL_DEFAULT),
`groq` / `openrouter` route the "solver" role there. Model calls are cached, so a rerun is free.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from factory import sandbox  # noqa: E402
from factory.evaluate.solver import write_patch  # noqa: E402
from factory.llm import load_prompt  # noqa: E402
from factory.schema import RepoPin  # noqa: E402

PAIRS = ["conflict-exclusive-group", "conflict-xor-group", "repetition-count-cap", "validation-disallow-empty"]


def solver_name(route: str) -> str:
    if route == "gemini":
        return os.environ.get("FACTORY_MODEL_DEFAULT", "gemini")
    return os.environ.get(f"FACTORY_{route.upper()}_MODEL", route)


def solve(route: str, pair: str, side: str, out_dir: Path) -> Path | None:
    task = ROOT / "tasks" / f"click-{pair}-{side}"
    pin = RepoPin(**json.loads((ROOT / "packages" / f"click-{pair}-{side}" / "evaluator" / "meta.json")
                              .read_text(encoding="utf-8"))["pin"])
    key = f"FACTORY_ROLES_{route.upper()}"
    saved = os.environ.get(key)
    if route != "gemini":
        os.environ[key] = "solver"  # only the solver role goes to this route during the call
    prompt = load_prompt("evaluate", "solver", ticket=(task / "instruction.md").read_text(encoding="utf-8"))
    out = out_dir / f"{route}_{pair}_{side}.patch"
    try:
        path, _ = write_patch(prompt, pin, out, role="solver", model=None, run_suite=True)
    finally:
        if saved is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = saved
    return Path(path) if Path(path).is_file() and Path(path).read_text().strip() else None


def grade(patch: Path | None, pair: str, side: str) -> str:
    """pass, or 'k/n' feature tests passing, or 'no patch' / 'does not apply'."""
    if patch is None:
        return "no patch"
    pin = RepoPin(**json.loads((ROOT / "packages" / f"click-{pair}-{side}" / "evaluator" / "meta.json")
                              .read_text(encoding="utf-8"))["pin"])
    if not sandbox.apply_check(pin, str(patch))[0]:
        return "does not apply"
    tests = ROOT / "tasks" / f"click-{pair}-{side}" / "tests" / "test_feature.py"
    run = sandbox.run_tests(pin, [str(patch)], [str(tests)], pair_id="twin-solver")
    n = len(run.passed) + len(run.failed)
    return "pass" if not run.failed and run.passed else f"{len(run.passed)}/{n}"


def verdict(own: str, twin: str) -> str:
    if own == "pass" and twin != "pass":
        return "followed its ticket"
    if own == "pass" and twin == "pass":
        return "passes both: investigate the tests"
    if own in ("no patch", "does not apply"):
        return "no usable patch"
    return "missed its own ticket" + ("" if twin != "pass" else ", but meets the twin's")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("routes", nargs="+", choices=["gemini", "groq", "openrouter"])
    ap.add_argument("--out", type=Path, default=ROOT / "report" / "twin_solver_matrix.md")
    a = ap.parse_args()
    patches = ROOT / "report" / "twin_solver_patches"
    patches.mkdir(parents=True, exist_ok=True)
    rows = []
    for route in a.routes:
        jobs = [(pair, side) for pair in PAIRS for side in "AB"]
        made = {}
        for pair, side in jobs:  # sequential: the solver role env var is process-wide
            try:
                made[pair, side] = solve(route, pair, side, patches)
            except Exception as e:  # a provider error on one ticket must not lose the rest
                print(f"{route} {pair} {side}: solver error {e}", flush=True)
                made[pair, side] = None
        with ThreadPoolExecutor(3) as ex:
            grades = dict(zip(
                [(p, s, g) for p, s in jobs for g in "AB"],
                ex.map(lambda k: grade(made[k[0], k[1]], k[0], k[2]), [(p, s, g) for p, s in jobs for g in "AB"])))
        for pair, side in jobs:
            twin = "B" if side == "A" else "A"
            own, other = grades[pair, side, side], grades[pair, side, twin]
            rows.append((solver_name(route), pair, side, own, other, verdict(own, other)))
            print(rows[-1], flush=True)
    followed = sum(r[5] == "followed its ticket" for r in rows)
    both = sum(r[5].startswith("passes both") for r in rows)
    lines = ["# Twin experiment with real solvers", "",
             "Each solver saw one ticket (`instruction.md`) and the base repo only. Its patch was graded against "
             "its own task's feature tests and its twin's (`scripts/twin_solver_matrix.py`, Docker). "
             "Patches are in `report/twin_solver_patches/`.", "",
             f"**{followed} of {len(rows)} patches followed their ticket** (pass their own tests, fail the twin's). "
             f"**{both} passed both**, which would point at a test that misses the changed rule.", "",
             "| Solver | Pair | Ticket | Own tests | Twin's tests | Verdict |", "|---|---|---|---|---|---|"]
    lines += [f"| {m} | {p} | {s} | {o} | {t} | {v} |" for m, p, s, o, t, v in rows]
    a.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(a.out)


if __name__ == "__main__":
    main()
