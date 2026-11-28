"""Differential search on the real golden pair (Task 6, step 3).

Docker only; the classification test also needs a model key.
"""
from pathlib import Path

import pytest

from factory.adapter_click import PIN
from factory.schema import Contract, load
from factory.validate.search import classify_finding, diff_search, same_outcome

GOLDEN = Path(__file__).resolve().parents[2] / "fixtures" / "golden"
NEEDED = ["contract_A.json", "ticket_A.md", "ticket_B.md", "ref_A.patch", "ref_B.patch"]

pytestmark = pytest.mark.skipif(not all((GOLDEN / n).exists() for n in NEEDED),
                                reason="golden pair not committed")


@pytest.fixture(scope="module")
def golden_finding():
    contract = load(Contract, GOLDEN / "contract_A.json")
    return diff_search(PIN, str(GOLDEN / "ref_A.patch"), str(GOLDEN / "ref_B.patch"),
                       contract.demo_app, contract.grammar)


@pytest.mark.docker
def test_golden_refs_one_small_finding(golden_finding):
    [finding] = golden_finding
    inv = finding.invocation
    assert len(inv.argv) <= 3
    assert sorted(inv.argv) == ["--json", "--yaml"]  # the conflict, nothing else
    assert inv.env == {} and inv.input is None
    assert finding.replayed_fresh is True
    assert not same_outcome(finding.outcome_a, finding.outcome_b)
    assert finding.outcome_a.exit_code == 2  # A: usage error
    assert finding.outcome_b.exit_code == 0  # B: last option wins


@pytest.mark.docker
def test_same_patch_finds_nothing():
    contract = load(Contract, GOLDEN / "contract_A.json")
    ref = str(GOLDEN / "ref_A.patch")
    assert diff_search(PIN, ref, ref, contract.demo_app, contract.grammar, budget=40) == []


@pytest.mark.docker
@pytest.mark.llm
def test_golden_finding_is_pivot(golden_finding):
    [finding] = golden_finding
    tickets = [(GOLDEN / f"ticket_{s}.md").read_text() for s in "AB"]
    assert classify_finding(finding, *tickets) == "pivot"
