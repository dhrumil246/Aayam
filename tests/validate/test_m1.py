"""Milestone M1 on the golden pair (Task 8): before/after grader improvement.

1. The weak initial grader (graders/test_A_weak.py) accepts a held-out wrong patch.
2. diff_search(ref_A, wrong) finds a small case; derive_expectations writes the
   expected outcome from ticket A only; repair_grader adds it as a pivot test.
3. The repaired grader rejects the wrong patch and still accepts Heet's valid
   alternative (and ref_A).

M1 uses wrong_A_1 (order bug) and wrong_A_2 (error names neither option).
wrong_A_3 is left out on purpose: its defect only shows when conflicts are
declared by parameter name, which the golden demo app never does, so no
search over that app can find it (a G6h finding, see heldout/notes.md).

Skipped until Heet's held-out patches are in fixtures/golden/heldout/. Steps 1
and 2's search need Docker only; the repair needs a model key (llm marker).
Run artefacts go to runs/m1/ (gitignored); copy the summary into docs/m1.md.
"""
import dataclasses
import json
import shutil
from pathlib import Path

import pytest

from factory.adapter_click import PIN
from factory.gates_basic import parse_test_name
from factory.schema import Contract, load
from factory.validate import grader as grader_mod
from factory.validate.expect import derive_expectations
from factory.validate.search import diff_search

GOLDEN = Path(__file__).resolve().parents[2] / "fixtures" / "golden"
HELDOUT = GOLDEN / "heldout"
WEAK = GOLDEN / "graders" / "test_A_weak.py"
WRONG = [p for p in (HELDOUT / "wrong_A_1.patch", HELDOUT / "wrong_A_2.patch") if p.exists()]
VALID_ALT = HELDOUT / "valid_alt_A.patch"
OUT = Path("runs") / "m1"

pytestmark = [
    pytest.mark.docker,
    pytest.mark.skipif(not WRONG or not VALID_ALT.exists(),
                       reason="waiting for Heet's held-out patches in fixtures/golden/heldout/"),
]


def run_tests(patch, grader_path):
    from factory.sandbox import run_tests as _run
    return _run(PIN, [str(patch)], [str(grader_path)], pair_id="m1")


def contract_a() -> Contract:
    return load(Contract, GOLDEN / "contract_A.json")


def accepted(run) -> bool:
    return not run.failed and bool(run.passed)


@pytest.fixture(scope="module")
def weak_results():
    """Which held-out wrong patches the weak grader lets through (before)."""
    return {p.name: run_tests(p, WEAK) for p in WRONG}


def test_m1_before_weak_grader_accepts_the_wrong_patches(weak_results):
    assert weak_results and all(accepted(r) for r in weak_results.values()), \
        {n: r.failed for n, r in weak_results.items()}


def test_m1_weak_grader_still_accepts_correct_patches():
    assert accepted(run_tests(GOLDEN / "ref_A.patch", WEAK))
    assert accepted(run_tests(VALID_ALT, WEAK))


def test_m1_search_finds_each_bug():
    c = contract_a()
    ref = str(GOLDEN / "ref_A.patch")
    found = {p.name: diff_search(PIN, ref, str(p), c.demo_app, c.grammar) for p in WRONG}
    for name, findings in found.items():
        [f] = findings
        assert f.replayed_fresh and len(f.invocation.argv) <= c.grammar.get("max_tokens", 6)
    if "wrong_A_1.patch" in found:  # order bug: behaviour differs on the reversed order
        [f] = found["wrong_A_1.patch"]
        assert f.invocation.argv == ["--yaml", "--json"]
        assert (f.outcome_a.exit_code, f.outcome_b.exit_code) == (2, 0)
    if "wrong_A_2.patch" in found:  # same exit code; the message doesn't name the options
        [f] = found["wrong_A_2.patch"]
        assert sorted(f.invocation.argv) == ["--json", "--yaml"]
        assert "--yaml" not in f.outcome_b.output


@pytest.mark.llm
def test_m1_after_repaired_grader(weak_results):
    c = contract_a()
    ticket = (GOLDEN / "ticket_A.md").read_text()
    pivot = c.pivot().id
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {"pair": c.pair_id, "initial_grader": str(WEAK), "cases": []}

    for name, before in weak_results.items():
        if not accepted(before):
            continue
        wrong = HELDOUT / name
        repaired = OUT / f"test_A_{wrong.stem}.py"
        shutil.copy(WEAK, repaired)

        [finding] = diff_search(PIN, str(GOLDEN / "ref_A.patch"), str(wrong), c.demo_app, c.grammar)
        finding.label = "pivot"  # the case separates ref_A from a wrong A on the pivot rule
        # Same arguments as repair_grader, so the summary records the checks that end up in the grader.
        expectations = derive_expectations(ticket, finding.invocation, pivot, demo_app=c.demo_app, allow_empty=True)
        grader_mod.repair_grader(c, ticket, str(repaired), "", [finding])

        after_wrong = run_tests(wrong, repaired)
        after_valid = run_tests(VALID_ALT, repaired)
        after_ref = run_tests(GOLDEN / "ref_A.patch", repaired)
        new_kills = {t: k for t, k in after_wrong.failed.items()
                     if parse_test_name(t)[0] == "new" and "__pivot_case_" in t}

        summary["cases"].append({
            "wrong_patch": name,
            "before": {"accepted": True, "log": before.log_path},
            "finding": {"invocation": dataclasses.asdict(finding.invocation),
                        "ref_A": dataclasses.asdict(finding.outcome_a),
                        "wrong": dataclasses.asdict(finding.outcome_b)},
            "expectations_from_ticket": [dataclasses.asdict(a) for a in expectations],
            "repaired_grader": str(repaired),
            "after": {"wrong_rejected_by": new_kills, "valid_alt_accepted": accepted(after_valid),
                      "ref_A_accepted": accepted(after_ref),
                      "logs": [after_wrong.log_path, after_valid.log_path, after_ref.log_path]},
        })
        assert new_kills and set(new_kills.values()) == {"assertion"}, after_wrong.failed
        assert accepted(after_valid), after_valid.failed
        assert accepted(after_ref), after_ref.failed

    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    assert summary["cases"], "no wrong patch was accepted by the weak grader"
