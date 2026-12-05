"""Three-way diagnosis of a blind-solver patch (design §8, stage 7). Owner: Heet.

The judge sees only the ticket, one invocation and two outcomes: never the
grader source or the reference patch.
"""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path

from factory import sandbox
from factory.llm import llm_json, load_prompt
from factory.schema import Finding, Outcome, Pair, Patch
from factory.validate import search

VERDICTS = ("pass", "solver_mistake", "grader_mistake", "ambiguous_ticket", "solver_failed_to_build")


def _outcome_json(o: Outcome) -> str:
    return json.dumps(dataclasses.asdict(o), indent=2)


def judge(ticket: str, finding: Finding, demo_app: str = "") -> dict:
    """Does the ticket decide the right outcome? Result 1 = outcome_a, result 2 = outcome_b.

    The demo app is shown because it says what the call runs (e.g. which options conflict);
    it is written from the ticket, never from the reference.
    """
    inv = finding.invocation
    reply = llm_json(load_prompt("evaluate", "judge", ticket=ticket, demo_app=demo_app or "(not available)",
                                 argv=json.dumps(inv.argv),
                                 env=json.dumps(inv.env, sort_keys=True), stdin=json.dumps(inv.input),
                                 outcome_1=_outcome_json(finding.outcome_a),
                                 outcome_2=_outcome_json(finding.outcome_b)), role="judge")
    if not isinstance(reply, dict) or not isinstance(reply.get("ticket_decides"), bool):
        raise ValueError(f"judge reply is missing ticket_decides: {reply!r}")
    return reply


def _result(verdict: str, rationale: str, suggested_fix: str = "", finding: Finding | None = None, **extra) -> dict:
    return {"verdict": verdict, "finding": dataclasses.asdict(finding) if finding else None,
            "rationale": rationale, "suggested_fix": suggested_fix, **extra}


def diagnose(pair: Pair, side: str, solver_patch: Patch) -> dict:
    """Grade the solver patch; on failure, find a disagreeing input and ask the judge whose fault it is."""
    path = solver_patch.path
    if not Path(path).is_file() or not Path(path).read_text().strip() or not sandbox.apply_check(pair.pin, path)[0]:
        return _result("solver_failed_to_build", "The solver's patch is empty or does not apply.")
    run = sandbox.run_tests(pair.pin, [path], [pair.graders[side]], pair_id=pair.seed.pair_id)
    if not run.failed:
        return _result("pass", f"Passes all {len(run.passed)} grader tests without seeing the reference.")
    failing = sorted(run.failed)
    if not run.passed and set(run.failed.values()) <= {"error", "collection"}:
        return _result("solver_failed_to_build", "Every grader test errored: the patched click does not load.",
                       failing_tests=failing)

    c = pair.contracts[side]
    found = search.diff_search(pair.pin, pair.references[side].path, path, c.demo_app, c.grammar)
    if not found:
        return _result("solver_mistake", "The grader fails the patch, but no input within the contract grammar "
                       "makes it disagree with the reference, so the failure is outside what search explores; "
                       "the validated grader is trusted.", failing_tests=failing)
    finding = found[0]
    j = judge(pair.tickets[side], finding, c.demo_app)
    if not j["ticket_decides"]:
        clause = j.get("missing_clause") or "a sentence that decides this case"
        return _result("ambiguous_ticket", j.get("rationale", ""),
                       f"Either add clause: {clause} Or accept either outcome in {', '.join(failing)}.",
                       finding, failing_tests=failing)
    if j.get("allowed_2"):
        return _result("grader_mistake", j.get("rationale", ""),
                       f"Relax {', '.join(failing)}: the ticket allows the solver's outcome for this call.",
                       finding, failing_tests=failing)
    return _result("solver_mistake", j.get("rationale", ""), "", finding, failing_tests=failing)
