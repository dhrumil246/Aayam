"""Task packages (design §11) and offline replay. Owner: Heet.

`replay` never imports `factory.llm` (D-2): it re-runs saved patches, tests and
inputs and compares them with `evidence/`. Export records that evidence by
calling the same `_measure`, so export and replay can't drift apart. Data
derived from the measurement (assertion checks, traceability) is written by
export only and never compared.
"""
from __future__ import annotations

import dataclasses
import json
import os
import shutil
from pathlib import Path

from factory import adapter_click, sandbox, worker
from factory.schema import Invocation, Pair, RepoPin

TWIN = {"A": "B", "B": "A"}
PATCH_DIRS = ("mutants", "heldout", "solver")
REPLAY_SH = 'FACTORY_OFFLINE=1 python -m factory replay "$(dirname "$0")/.."\n'


def package_name(pair_id: str, side: str) -> str:
    return f"click-{pair_id}-{side}"


def _state(pair_id: str) -> dict:
    path = adapter_click._runs() / pair_id / "state.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _recorded_patches(state: dict, side: str) -> dict[str, list[dict]]:
    """Every mutant, held-out and solver patch the pipeline recorded for one side."""
    valid_alt = (state.get("valid_alt") or {}).get(side)
    return {
        "mutants": (state.get("mutants") or {}).get(side, []),
        "heldout": (state.get("heldout") or {}).get(side, []) + ([valid_alt] if valid_alt else []),
        "solver": [v["patch"] for k, v in (state.get("solver") or {}).items() if k.endswith(f":{side}")],
    }


def _cost(pair_id: str) -> float:
    path = adapter_click._runs() / "costs.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] if path.exists() else []
    return round(sum(r.get("usd", 0) for r in rows if r.get("pair_id") == pair_id), 4)


# ---- measurement shared by export and replay (model-free) -------------------

def _measure(pkg: Path, logs: list[str] | None = None) -> dict[str, dict]:
    """Re-run everything a package claims; returns {evidence file name: content}."""
    ev = pkg / "evaluator"
    meta = json.loads((ev / "meta.json").read_text(encoding="utf-8"))
    pin = RepoPin(**meta["pin"])
    final, initial = ev / "tests" / "test_feature.py", ev / "tests" / "test_feature_initial.py"

    def grade(patch: Path | None, grader: Path = final) -> dict[str, str]:
        run = sandbox.run_tests(pin, [str(patch)] if patch else [], [str(grader)])
        if logs is not None:
            logs.append(run.log_path)
        return {**{t: "passed" for t in run.passed}, **run.failed}

    def patches(sub: str) -> list[Path]:
        return sorted((ev / "patches" / sub).glob("*.patch"))

    solution = ev / "solution.patch"
    suite = sandbox.run_tests(pin, [str(solution)])
    probe = Invocation(**meta["probe"])
    call = lambda p: dataclasses.asdict(worker.fresh_call(pin, str(p), meta["demo_app"], probe))  # noqa: E731
    return {
        "matrix.json": {"base": grade(None), "reference": grade(solution),
                        "existing_suite_failed": sorted(suite.failed)},
        "probe.json": {"outcomes": {"reference": call(solution),
                                    "twin_reference": call(ev / "patches" / "twin_reference.patch")}},
        "mutants.json": {"grades": {p.name: grade(p) for p in patches("mutants")}},
        "heldout.json": {"grades": {p.name: {"initial": grade(p, initial), "final": grade(p)}
                                    for p in patches("heldout")}},
        "solver.json": {"grades": {p.name: grade(p) for p in patches("solver")}},
    }


def _diffs(stored: dict[str, dict], fresh: dict[str, dict]) -> list[dict]:
    return [{"file": f"evidence/{name}", "key": key, "expected": stored.get(name, {}).get(key), "got": value}
            for name, content in fresh.items() for key, value in content.items()
            if stored.get(name, {}).get(key) != value]


def replay(package_dir: Path) -> dict:
    """Re-run a package from saved files only and compare with its evidence/."""
    pkg = Path(package_dir)
    pkg = pkg.parent if pkg.name == "evaluator" else pkg
    evidence = pkg / "evaluator" / "evidence"
    stored = {name: json.loads((evidence / name).read_text(encoding="utf-8")) if (evidence / name).exists() else {}
              for name in ("matrix.json", "probe.json", "mutants.json", "heldout.json", "solver.json")}
    diffs = _diffs(stored, _measure(pkg))
    return {"matches": not diffs, "diffs": diffs}


# ---- export ------------------------------------------------------------------

def _derived(pair: Pair, side: str, measured: dict[str, dict], patch_meta: dict[str, dict]) -> dict[str, dict]:
    """Evidence computed from a measurement plus pair data; export-only, so it may use the validators."""
    from factory.gates_basic import parse_test_name
    from factory.schema import Outcome
    from factory.validate.expect import check

    contract = pair.contracts[side]
    asserts = [a for a in pair.expectations.get(side, []) if a.requirement_id == contract.pivot().id]
    outcomes = measured["probe.json"]["outcomes"]
    checks = {who: [{"assertion": a.python, "ok": ok} for a, ok in check(asserts, Outcome(**o))]
              for who, o in outcomes.items()}
    tests = sorted(measured["matrix.json"]["reference"])
    kills = {name: sorted(t for t, kind in grades.items() if kind != "passed" and "::" in t)
             for name, grades in measured["mutants.json"]["grades"].items()}
    trace = {r.id: {"text": r.text, "pivot": r.pivot,
                    "tests": [t for t in tests if r.id in parse_test_name(t)[1]],
                    "killed_mutants": [m for m, k in kills.items()
                                       if k and patch_meta.get(f"mutants/{m}", {}).get("requirement_id") == r.id]}
             for r in contract.requirements}
    return {"probe.json": {"invocation": dataclasses.asdict(contract.probe),
                           "expectations": [dataclasses.asdict(a) for a in asserts], "checks": checks},
            "mutants.json": {"killed_by": kills},
            "trace.json": trace}


def _write_package(pair: Pair, side: str, pkg: Path) -> Path:
    pid, contract, ev = pair.seed.pair_id, pair.contracts[side], pkg / "evaluator"
    shutil.rmtree(pkg, ignore_errors=True)
    for d in ("env", "evaluator/tests", "evaluator/evidence/logs", *(f"evaluator/patches/{s}" for s in PATCH_DIRS)):
        (pkg / d).mkdir(parents=True, exist_ok=True)
    (pkg / "task.md").write_text(pair.tickets[side], newline="\n", encoding="utf-8")
    shutil.copy(adapter_click.ROOT / "docker" / "click.Dockerfile", pkg / "env" / "Dockerfile")
    shutil.copy(adapter_click.ROOT / "docker" / "requirements.lock", pkg / "env" / "requirements.lock")

    grader = Path(pair.graders[side])
    initial = grader.with_name(f"test_{side}_initial.py")  # pipeline.py's pre-repair snapshot
    shutil.copy(pair.references[side].path, ev / "solution.patch")
    shutil.copy(pair.references[TWIN[side]].path, ev / "patches" / "twin_reference.patch")
    shutil.copy(grader, ev / "tests" / "test_feature.py")
    shutil.copy(initial if initial.exists() else grader, ev / "tests" / "test_feature_initial.py")

    patch_meta: dict[str, dict] = {}
    for sub, rows in _recorded_patches(_state(pid), side).items():
        for row in rows:
            src = Path(row["path"])
            if src.is_file():  # solver patches are already named <model>_<side>.patch
                shutil.copy(src, ev / "patches" / sub / src.name)
                patch_meta[f"{sub}/{src.name}"] = {k: v for k, v in row.items() if k != "path"}
    (ev / "patches" / "index.json").write_text(json.dumps(patch_meta, indent=2, sort_keys=True), encoding="utf-8")

    (ev / "regression.txt").write_text(
        "Inside env/ (the pinned image): python -m pytest tests/\n\nExcluded identically in every run:\n"
        + "".join(f"  {t}\n" for t in [*adapter_click.FLAKY, *adapter_click.ENV_EXCLUDED]), newline="\n", encoding="utf-8")
    (ev / "replay.sh").write_text("#!/bin/sh\n" + REPLAY_SH, newline="\n", encoding="utf-8")
    os.chmod(ev / "replay.sh", 0o755)
    (ev / "meta.json").write_text(json.dumps({
        "pair_id": pid, "side": side, "twin_package": package_name(pid, TWIN[side]),
        "family": pair.seed.family, "pin": dataclasses.asdict(pair.pin),
        "pivot_clause": dataclasses.asdict(contract.pivot()),
        "demo_app": contract.demo_app, "probe": dataclasses.asdict(contract.probe),
        "reference_model": pair.references[side].model, "cost_usd": _cost(pid),
        "gates": [dataclasses.asdict(g) for g in pair.gates if g.detail.get("side") in (side, None)],
    }, indent=2, sort_keys=True), encoding="utf-8")

    logs: list[str] = []
    measured = _measure(pkg, logs)
    evidence = {name: dict(content) for name, content in measured.items()}
    for name, extra in _derived(pair, side, measured, patch_meta).items():
        evidence.setdefault(name, {}).update(extra)
    for name, content in evidence.items():
        (ev / "evidence" / name).write_text(json.dumps(content, indent=2, sort_keys=True), encoding="utf-8")
    for log in logs:
        if Path(log).is_file():
            shutil.copy(log, ev / "evidence" / "logs" / Path(log).name)
    return pkg


def export_pair(pair: Pair, out_dir: Path) -> list[Path]:
    """Write both side packages under `out_dir`, plus pairs/<pair_id>.json beside it."""
    out_dir = Path(out_dir)
    pid = pair.seed.pair_id
    written = [_write_package(pair, s, out_dir / package_name(pid, s)) for s in ("A", "B")]
    link = out_dir.parent / "pairs" / f"{pid}.json"
    link.parent.mkdir(parents=True, exist_ok=True)
    g5 = next((g.detail for g in pair.gates if g.gate == "G5"), {})
    link.write_text(json.dumps({
        "pair_id": pid, "packages": {s: package_name(pid, s) for s in ("A", "B")},
        "probe": dataclasses.asdict(pair.contracts["A"].probe),
        "pivots": {s: dataclasses.asdict(pair.contracts[s].pivot()) for s in ("A", "B")},
        "cross_grade": g5.get("cross", {}),
    }, indent=2, sort_keys=True), encoding="utf-8")
    return written + [link]
