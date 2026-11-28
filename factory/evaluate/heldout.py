"""Held-out wrong patches, valid alternatives and gate G6h. Owner: Heet.

Every patch here is written from the ticket and the base repo only, before
any reference exists. G6h is measurement: it never feeds a grader repair.
"""
from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

from factory import sandbox
from factory.evaluate import diagnose
from factory.evaluate.solver import write_patch
from factory.llm import llm_json, load_prompt
from factory.schema import GateResult, Pair, Patch, RepoPin
from factory.validate import search


def _model() -> str | None:
    return os.environ.get("FACTORY_MODEL_HELDOUT")  # ideally not the reference writer's model


def make_heldout(ticket: str, pin: RepoPin, out_dir: Path, n_wrong: int = 3) -> list[Patch]:
    """`n_wrong` plausible wrong patches, each breaking one requirement (kind="heldout_wrong")."""
    reply = llm_json(load_prompt("evaluate", "heldout_ideas", ticket=ticket, n=n_wrong),
                     role="heldout", model=_model())
    ideas = (reply.get("mistakes") if isinstance(reply, dict) else None) or []
    patches = []
    for i, idea in enumerate(ideas[:n_wrong], 1):
        task = load_prompt("evaluate", "heldout_wrong", ticket=ticket, mistake=idea.get("mistake", ""),
                           requirement_id=idea.get("requirement_id", ""))
        path, error = write_patch(task, pin, Path(out_dir) / f"wrong_{i}.patch", role="heldout", model=_model())
        if error is None:
            patches.append(Patch(str(path), "heldout_wrong", requirement_id=idea.get("requirement_id"),
                                 model=_model()))
    return patches


def valid_alternative(ticket: str, pin: RepoPin, out: Path) -> Patch:
    """A correct patch with a different design from the obvious one (kind="valid_alt")."""
    path, _ = write_patch(load_prompt("evaluate", "valid_alt", ticket=ticket), pin, Path(out),
                          role="valid_alt", model=_model(), run_suite=True)
    return Patch(str(path), "valid_alt", model=_model())


def _accepts(pair: Pair, grader: str, patch: Patch) -> bool:
    run = sandbox.run_tests(pair.pin, [patch.path], [grader], pair_id=pair.seed.pair_id)
    return bool(run.passed) and not run.failed


def importable(grader: Path, tmp: Path) -> str:
    """pytest can't import `test_A.initial.py` (a dot in a module name): run a copy as `test_A_initial.py`."""
    if "." not in grader.stem:
        return str(grader)
    copy = tmp / f"{grader.stem.replace('.', '_')}.py"
    shutil.copy(grader, copy)
    return str(copy)


def _actually_valid(pair: Pair, side: str, patch: Patch) -> bool:
    """A "wrong" patch the final grader accepts: does the judge say the ticket allows its behaviour?"""
    c = pair.contracts[side]
    found = search.diff_search(pair.pin, pair.references[side].path, patch.path, c.demo_app, c.grammar)
    return bool(found) and diagnose.judge(pair.tickets[side], found[0])["allowed_2"] is True


def g6h_heldout(pair: Pair, side: str, patches: list[Patch]) -> GateResult:
    """Initial vs final grader on held-out wrong patches; the valid alternative must pass the final one.

    Wrong patches that don't apply graded nothing and are left out of the counts. A
    wrong patch the final grader accepts and the judge calls correct is recorded as
    "heldout_actually_valid" and not counted against the grader.
    """
    final = pair.graders[side]
    snapshot = Path(final).with_name(f"test_{side}.initial.py")
    per_patch: dict[str, dict] = {}
    with tempfile.TemporaryDirectory() as tmp:
        initial = importable(snapshot, Path(tmp)) if snapshot.exists() else final
        for p in patches:
            row = per_patch[p.path] = {"kind": p.kind}
            if not sandbox.apply_check(pair.pin, p.path)[0]:
                row["verdict"] = "did_not_apply"
                continue
            row["final"] = _accepts(pair, final, p)
            if p.kind == "heldout_wrong":
                row["initial"] = _accepts(pair, initial, p)
                if row["final"] and _actually_valid(pair, side, p):
                    row["verdict"] = "heldout_actually_valid"
    wrong = [r for r in per_patch.values() if r["kind"] == "heldout_wrong" and "verdict" not in r]
    alts = [r for r in per_patch.values() if r["kind"] == "valid_alt"]
    detail = {
        "initial_accepted_wrong": sum(r["initial"] for r in wrong),
        "final_accepted_wrong": sum(r["final"] for r in wrong),
        "valid_alt_passes": bool(alts) and all(r.get("final") for r in alts),
        "per_patch": per_patch,
    }
    if not detail["valid_alt_passes"]:
        detail["reason"] = ("no valid alternative applied" if not alts or any("verdict" in r for r in alts)
                            else "the final grader rejects the valid alternative")
    return GateResult("G6h", passed=detail["valid_alt_passes"], detail=detail)
