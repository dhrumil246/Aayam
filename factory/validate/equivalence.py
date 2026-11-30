"""Is a surviving mutant actually wrong, judged by the ticket?

Owner: Urja. Used by G6 for survivors (mutants the grader didn't kill).
Search finds an input where the reference and the mutant disagree; the
expected outcome for that input is written from the ticket only
(`derive_expectations`, as in G5 and `repair_grader`). The mutant is
"equivalent under the ticket" when its outcome meets every assertion, so the
difference is only in something the ticket leaves open (e.g. the order of
option names in a message). Otherwise it's a real gap the grader should catch.

The verdict is a checked fact about the mutant's output, never a model's label.
"""
from __future__ import annotations

import dataclasses

from factory.schema import Pair, Patch
from factory.validate import expect, search

EQUIVALENT = "equivalent"            # no difference, or the ticket allows the mutant's outcome
GAP = "gap"                          # the mutant breaks a ticket-derived assertion
UNCLEAR = "unclear"                  # the reference itself fails the assertions: don't decide


def ticket_equivalence(pair: Pair, side: str, mutant: Patch) -> dict:
    """Judge one surviving mutant against the ticket.

    Returns {"verdict": "equivalent" | "gap" | "unclear", "reason": str, ...} with
    the distinguishing case, the assertions and which ones each side failed, so
    G6 can log it and repair can use the case for a "gap".
    """
    contract = pair.contracts[side]
    findings = search.diff_search(pair.pin, pair.references[side].path, mutant.path,
                                  contract.demo_app, contract.grammar)
    if not findings:
        return {"verdict": EQUIVALENT, "reason": "no distinguishing input within the contract grammar"}

    finding = findings[0]
    requirement = mutant.requirement_id or contract.pivot().id
    assertions = expect.derive_expectations(pair.tickets[side], finding.invocation, requirement,
                                            demo_app=contract.demo_app, allow_empty=True)
    result = {
        "invocation": dataclasses.asdict(finding.invocation),
        "outcome_reference": dataclasses.asdict(finding.outcome_a),
        "outcome_mutant": dataclasses.asdict(finding.outcome_b),
        "requirement": requirement,
        "assertions": [a.python for a in assertions],
    }
    if not assertions:
        return {**result, "verdict": EQUIVALENT,
                "reason": f"the ticket determines nothing about this input for {requirement}"}

    ref_failed = [a.python for a, ok in expect.check(assertions, finding.outcome_a) if not ok]
    mut_failed = [a.python for a, ok in expect.check(assertions, finding.outcome_b) if not ok]
    result.update(reference_failed=ref_failed, mutant_failed=mut_failed)
    if ref_failed:
        return {**result, "verdict": UNCLEAR,
                "reason": "the reference fails the ticket-derived assertions too; not deciding"}
    if mut_failed:
        return {**result, "verdict": GAP, "reason": "the mutant breaks what the ticket requires here"}
    return {**result, "verdict": EQUIVALENT,
            "reason": "the mutant meets everything the ticket requires on the distinguishing input"}
