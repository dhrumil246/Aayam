"""Held-out wrong patches, valid alternatives and gate G6h. Owner: Heet.

Every patch here is written from the ticket and the base repo only, before
any reference exists. G6h is measurement: it never feeds a grader repair.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from factory import sandbox
from factory.evaluate import diagnose
from factory.evaluate.solver import write_patch
from factory.llm import llm_json, load_prompt
from factory.schema import GateResult, Pair, Patch, RepoPin
from factory.validate import search

MAX_IDEA_TRIES = 3


def _model() -> str | None:
    return os.environ.get("FACTORY_MODEL_HELDOUT")  # ideally not the reference writer's model


def _ideas(ticket: str, n_wrong: int) -> list[dict]:
    """The mistakes to write. Empty or cut-off JSON gets a fresh prompt (so not the cached bad
    reply); after MAX_IDEA_TRIES there are no held-out patches for this side. They are
    measurement only, so a provider hiccup must never reject the pair."""
    prompt = load_prompt("evaluate", "heldout_ideas", ticket=ticket, n=n_wrong)
    for attempt in range(1, MAX_IDEA_TRIES + 1):
        ask = prompt if attempt == 1 else f"{prompt}\n\nAttempt {attempt}: your last reply was cut off. Keep it short."
        try:
            reply = llm_json(ask, role="heldout", model=_model())
        except json.JSONDecodeError:
            continue
        return (reply.get("mistakes") if isinstance(reply, dict) else None) or []
    return []


def make_heldout(ticket: str, pin: RepoPin, out_dir: Path, n_wrong: int = 3) -> list[Patch]:
    """`n_wrong` plausible wrong patches, each breaking one requirement (kind="heldout_wrong")."""
    ideas = _ideas(ticket, n_wrong)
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


def _ticket_allows(pair: Pair, side: str, patch: Patch) -> bool | None:
    """Does the ticket allow this patch's behaviour where it differs from the reference?
    The judge sees only the ticket, the demo app and the two outcomes. None: no difference found."""
    c = pair.contracts[side]
    found = search.diff_search(pair.pin, pair.references[side].path, patch.path, c.demo_app, c.grammar)
    return diagnose.judge(pair.tickets[side], found[0], c.demo_app)["allowed_2"] is True if found else None


def g6h_heldout(pair: Pair, side: str, patches: list[Patch]) -> GateResult:
    """Initial vs final grader on held-out wrong patches; the valid alternative must pass the final one.

    Wrong patches that don't apply graded nothing and are left out of the counts. A
    wrong patch the final grader accepts and the judge calls correct is recorded as
    "heldout_actually_valid" and not counted against the grader. Symmetrically, a
    valid alternative the final grader rejects and the judge says the ticket forbids is
    "valid_alt_actually_wrong": the grader was right, so it doesn't fail the gate, but
    `valid_alt_passes` is None (no evidence either way) and `note` says so.
    """
    final = pair.graders[side]
    snapshot = Path(final).with_name(f"test_{side}_initial.py")  # written by pipeline.py before any repair
    initial = str(snapshot) if snapshot.exists() else final
    per_patch: dict[str, dict] = {}
    for p in patches:
        row = per_patch[p.path] = {"kind": p.kind}
        if not sandbox.apply_check(pair.pin, p.path)[0]:
            row["verdict"] = "did_not_apply"
            continue
        row["final"] = _accepts(pair, final, p)
        if p.kind == "heldout_wrong":
            row["initial"] = _accepts(pair, initial, p)
            if row["final"] and _ticket_allows(pair, side, p):
                row["verdict"] = "heldout_actually_valid"
        elif not row["final"] and _ticket_allows(pair, side, p) is False:
            row["verdict"] = "valid_alt_actually_wrong"
    wrong = [r for r in per_patch.values() if r["kind"] == "heldout_wrong" and "verdict" not in r]
    alts = [r for r in per_patch.values() if r["kind"] == "valid_alt"]
    judged_wrong = [r for r in alts if r.get("verdict") == "valid_alt_actually_wrong"]
    unapplied = [r for r in alts if r.get("verdict") == "did_not_apply"]
    usable = [r for r in alts if "verdict" not in r]
    detail = {
        "initial_accepted_wrong": sum(r["initial"] for r in wrong),
        "final_accepted_wrong": sum(r["final"] for r in wrong),
        "valid_alt_passes": bool(usable) and all(r.get("final") for r in usable),
        "per_patch": per_patch,
    }
    if initial != final:
        # An initial grader that also rejects the correct reference rejects everything, so its
        # "initial_accepted_wrong" isn't evidence; the report leaves such sides out of the comparison.
        detail["initial_passes_reference"] = _accepts(pair, initial, pair.references[side])
    passed = detail["valid_alt_passes"]
    if alts and not usable:  # no evidence either way about the grader on a correct alternative
        detail["valid_alt_passes"], passed = None, True
        detail["note"] = "; ".join(
            ["no correct valid alternative: the model's alternative broke the ticket and the grader rejected it"] * bool(judged_wrong)
            + ["the valid alternative did not apply to the pinned repo, so it graded nothing"] * bool(unapplied))
    elif not passed:
        detail["reason"] = "no valid alternative" if not alts else "the final grader rejects the valid alternative"
    return GateResult("G6h", passed=passed, detail=detail)
