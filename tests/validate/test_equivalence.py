"""Ticket-based equivalence for surviving mutants, with fake search and model (no Docker, no key)."""
import pytest

from factory.schema import Assertion, Finding, Invocation, Outcome, Patch
from factory.validate import equivalence, expect, search

NAMES_BOTH = [Assertion("R4", "usage error", "outcome.exit_code == 2"),
              Assertion("R4", "names both", "'--json' in outcome.output and '--yaml' in outcome.output")]
REF = Outcome(2, "Error: Options '--json', '--yaml' cannot be used together.\n")


@pytest.fixture
def fake(monkeypatch):
    state = {"finding": None, "assertions": NAMES_BOTH, "derive_calls": []}

    def diff_search(pin, patch_a, patch_b, demo_app, grammar, budget=200):
        return [state["finding"]] if state["finding"] else []

    def derive(ticket, inv, requirement_id, *, demo_app="", allow_empty=False):
        state["derive_calls"].append((ticket, inv.argv, requirement_id))
        state["derive_kwargs"] = {"demo_app": demo_app, "allow_empty": allow_empty}
        return list(state["assertions"])

    monkeypatch.setattr(search, "diff_search", diff_search)
    monkeypatch.setattr(expect, "derive_expectations", derive)
    return state


def mutant(req="R4"):
    return Patch("mutant_A_R4.patch", "mutant", side="A", requirement_id=req)


def finding(mutant_outcome, argv=("--yaml", "--json")):
    return Finding(Invocation(list(argv)), REF, mutant_outcome, replayed_fresh=True)


def test_no_difference_is_equivalent(fake, pair):
    r = equivalence.ticket_equivalence(pair, "A", mutant())
    assert r["verdict"] == "equivalent"
    assert "no distinguishing input" in r["reason"]
    assert fake["derive_calls"] == []  # no model call needed


def test_option_order_in_message_is_equivalent(fake, pair):
    """Heet's case: same exit code, both options named, only their order differs (wording is open)."""
    fake["finding"] = finding(Outcome(2, "Error: Options '--yaml', '--json' cannot be used together.\n"))
    r = equivalence.ticket_equivalence(pair, "A", mutant())
    assert r["verdict"] == "equivalent", r
    assert r["mutant_failed"] == [] and r["reference_failed"] == []
    assert r["invocation"]["argv"] == ["--yaml", "--json"]


def test_real_gap_stays_a_survivor(fake, pair):
    fake["finding"] = finding(Outcome(0, "fmt=json verbose=False\n"))
    r = equivalence.ticket_equivalence(pair, "A", mutant())
    assert r["verdict"] == "gap"
    assert "outcome.exit_code == 2" in r["mutant_failed"]


def test_unnamed_options_is_a_gap(fake, pair):
    fake["finding"] = finding(Outcome(2, "Error: Conflicting options cannot be used together.\n"))
    r = equivalence.ticket_equivalence(pair, "A", mutant())
    assert r["verdict"] == "gap"
    assert r["mutant_failed"] == ["'--json' in outcome.output and '--yaml' in outcome.output"]


def test_reference_failing_too_is_unclear(fake, pair):
    fake["finding"] = Finding(Invocation(["--json", "--yaml"]), Outcome(0, "fmt=yaml"), Outcome(1, "boom"))
    r = equivalence.ticket_equivalence(pair, "A", mutant())
    assert r["verdict"] == "unclear"
    assert r["reference_failed"]


def test_ticket_determines_nothing_is_equivalent(fake, pair):
    fake["finding"] = finding(Outcome(0, "different\n"))
    fake["assertions"] = []
    r = equivalence.ticket_equivalence(pair, "A", mutant())
    assert r["verdict"] == "equivalent"
    assert "determines nothing" in r["reason"]


def test_uses_own_ticket_and_mutant_requirement(fake, pair):
    fake["finding"] = finding(Outcome(0, "x"))
    equivalence.ticket_equivalence(pair, "A", mutant("R2"))
    [(ticket, argv, req)] = fake["derive_calls"]
    assert ticket == pair.tickets["A"] and req == "R2" and argv == ["--yaml", "--json"]
    assert pair.tickets["B"] != ticket


def test_mutant_without_requirement_uses_pivot(fake, pair):
    fake["finding"] = finding(Outcome(0, "x"))
    equivalence.ticket_equivalence(pair, "A", mutant(None))
    assert fake["derive_calls"][0][2] == pair.contracts["A"].pivot().id


def test_passes_demo_app_and_allows_empty(fake, pair):
    """Equivalence asks whether the ticket says anything about this input, so [] is a valid answer."""
    fake["finding"] = finding(Outcome(0, "x"))
    equivalence.ticket_equivalence(pair, "A", mutant())
    assert fake["derive_kwargs"] == {"demo_app": pair.contracts["A"].demo_app, "allow_empty": True}
