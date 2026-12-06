"""Deterministic mutation sweep over every exported task (no model calls).

For each package, mutate the lines the reference solution adds with fixed AST operators
(flip a comparison, swap and/or, drop a `not`, negate an `if`, flip True/False, bump an
int, return None, replace a `raise` with `pass`), one change per mutant. Each mutant
patch runs against the task's feature tests in Docker; it is killed if any test fails.
Survivors are listed for inspection: some are equivalent (same behaviour on every input).

    FACTORY_OFFLINE=1 .venv/bin/python scripts/mutation_sweep.py [--cap 30] [--out report/mutation_sweep.md]
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from factory import sandbox  # noqa: E402
from factory.schema import RepoPin  # noqa: E402

FLIP = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.GtE, ast.GtE: ast.Lt, ast.Gt: ast.LtE, ast.LtE: ast.Gt,
        ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}


def added_lines(patch: str) -> dict[str, set[int]]:
    """file -> line numbers (in the patched file) that the patch adds."""
    out: dict[str, set[int]] = {}
    path, line = None, 0
    for raw in patch.splitlines():
        if raw.startswith("+++ b/"):
            path = raw[6:]
            out.setdefault(path, set())
        elif m := re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", raw):
            line = int(m.group(1))
        elif path and raw.startswith("+"):
            out[path].add(line)
            line += 1
        elif path and not raw.startswith("-") and not raw.startswith("\\"):
            line += 1
    return {p: ls for p, ls in out.items() if p.endswith(".py")}


def _mutations(node: ast.AST):
    """(label, mutated copy) for each operator that applies to this node."""
    import copy
    if isinstance(node, ast.Compare):
        for i, op in enumerate(node.ops):
            if type(op) in FLIP:
                m = copy.deepcopy(node)
                m.ops[i] = FLIP[type(op)]()
                yield f"{type(op).__name__} -> {FLIP[type(op)].__name__}", m
    elif isinstance(node, ast.BoolOp):
        m = copy.deepcopy(node)
        m.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
        yield "and <-> or", m
    elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        yield "drop not", copy.deepcopy(node.operand)
    elif isinstance(node, ast.Constant) and isinstance(node.value, bool):
        yield f"{node.value} -> {not node.value}", ast.Constant(not node.value)
    elif isinstance(node, ast.Constant) and type(node.value) is int:
        yield f"{node.value} -> {node.value + 1}", ast.Constant(node.value + 1)
    elif isinstance(node, ast.If) and not (isinstance(node.test, ast.UnaryOp) and isinstance(node.test.op, ast.Not)):
        yield "negate if", ast.UnaryOp(ast.Not(), copy.deepcopy(node.test))
    elif isinstance(node, ast.Return) and node.value is not None:
        yield "return None", ast.Return(ast.Constant(None))
    elif isinstance(node, ast.Raise):
        yield "raise -> pass", ast.Pass()


def _offsets(text: str) -> list[int]:
    starts, total = [], 0
    for line in text.splitlines(keepends=True):
        starts.append(total)
        total += len(line.encode("utf-8"))
    return starts


def mutants(source: str, lines: set[int]):
    """(line, label, new source) for each single-node mutation on an added line."""
    tree, raw, starts = ast.parse(source), source.encode("utf-8"), _offsets(source)
    for node in ast.walk(tree):
        if getattr(node, "lineno", None) not in lines:
            continue
        for label, new in _mutations(node):
            target = node.test if isinstance(node, ast.If) else node  # `negate if` replaces only the test
            a = starts[target.lineno - 1] + target.col_offset
            b = starts[target.end_lineno - 1] + target.end_col_offset
            text = ast.unparse(new)
            if isinstance(node, ast.If) or isinstance(new, ast.UnaryOp):
                text = f"({text})"
            out = (raw[:a] + text.encode() + raw[b:]).decode("utf-8")
            try:
                ast.parse(out)
            except SyntaxError:
                continue
            yield node.lineno, label, out


def sweep(pkg: Path, cap: int, workers: int) -> dict:
    meta = json.loads((pkg / "evaluator" / "meta.json").read_text(encoding="utf-8"))
    pin = RepoPin(**meta["pin"])
    solution = (pkg / "evaluator" / "solution.patch").resolve()
    tests = str((pkg / "evaluator" / "tests" / "test_feature.py").resolve())
    tmp = Path(tempfile.mkdtemp(prefix="mut-"))
    work = tmp / "click"
    sandbox._checkout(pin, work)
    subprocess.run(["git", "add", "-A"], cwd=work, check=True)
    subprocess.run(["git", "-c", "user.email=m@x", "-c", "user.name=m", "commit", "-qm", "base"], cwd=work, check=True)
    subprocess.run(["git", "apply", str(solution)], cwd=work, check=True)
    cands = []
    for rel, lines in sorted(added_lines(solution.read_text(encoding="utf-8")).items()):
        f = work / rel
        original = f.read_text(encoding="utf-8")
        seen = set()
        for line, label, new in mutants(original, lines):
            if new in seen:
                continue
            seen.add(new)
            f.write_text(new, encoding="utf-8")
            diff = subprocess.run(["git", "diff"], cwd=work, capture_output=True, text=True).stdout
            f.write_text(original, encoding="utf-8")
            cands.append({"file": rel, "line": line, "op": label, "diff": diff})
    step = max(1, len(cands) / cap) if cap else 1
    picked = [cands[int(i * step)] for i in range(min(len(cands), cap or len(cands)))]
    for i, c in enumerate(picked):
        p = tmp / f"m{i}.patch"
        p.write_text(c.pop("diff"), encoding="utf-8")
        c["patch"] = str(p)

    def grade(c):
        run = sandbox.run_tests(pin, [c["patch"]], [tests], pair_id="mutation-sweep")
        c["killed"] = bool(run.failed) or not run.passed
        return c

    with ThreadPoolExecutor(workers) as ex:
        results = list(ex.map(grade, picked))
    return {"task": pkg.name, "candidates": len(cands), "graded": len(results),
            "killed": sum(r["killed"] for r in results),
            "survivors": [f'{r["file"]}:{r["line"]} {r["op"]}' for r in results if not r["killed"]]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cap", type=int, default=30, help="most mutants graded per task, spread evenly (0 = all)")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--out", type=Path, default=ROOT / "report" / "mutation_sweep.md")
    ap.add_argument("packages", nargs="*", type=Path)
    a = ap.parse_args()
    pkgs = a.packages or sorted((ROOT / "packages").glob("click-*"))
    rows = []
    for pkg in pkgs:
        r = sweep(pkg, a.cap, a.workers)
        print(f'{r["task"]}: killed {r["killed"]}/{r["graded"]} ({r["candidates"]} candidates)', flush=True)
        rows.append(r)
    k, g = sum(r["killed"] for r in rows), sum(r["graded"] for r in rows)
    lines = ["# Mutation sweep", "",
             "Deterministic AST mutants of each reference solution's added lines, graded by the task's feature "
             "tests in Docker (`scripts/mutation_sweep.py`, no model calls). This is on top of gate G6, whose "
             "mutants are written by a model per requirement.", "",
             f"**Total: {k} of {g} mutants killed ({100 * k / g:.1f}%).** Survivors are listed; some are equivalent "
             "(the same behaviour on every input), which no test can catch.", "",
             "| Task | Candidates | Graded | Killed | Score |", "|---|---:|---:|---:|---:|"]
    lines += [f'| {r["task"]} | {r["candidates"]} | {r["graded"]} | {r["killed"]} | '
              f'{100 * r["killed"] / max(r["graded"], 1):.0f}% |' for r in rows]
    lines += ["", "## Surviving mutants", ""]
    for r in rows:
        lines += [f'- **{r["task"]}**: ' + ("none" if not r["survivors"] else "; ".join(f"`{s}`" for s in r["survivors"]))]
    a.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(a.out)


if __name__ == "__main__":
    main()
