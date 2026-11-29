"""Real mutants on the golden pair: make_mutants, then G6 (with the ticket check) and G7.

Needs Docker and a model (llm marker). Mutants, the G6/G7 details and a short
summary are kept in runs/mutants_golden/ (gitignored) for inspection.
"""
import json
from pathlib import Path

import pytest

from factory.adapter_click import PIN
from factory.schema import Contract, Pair, Patch, Seed, load
from factory.validate.mutants import g6_mutants, make_mutants
from factory.validate.trace import g7_trace

GOLDEN = Path(__file__).resolve().parents[2] / "fixtures" / "golden"
OUT = Path("runs") / "mutants_golden"

pytestmark = [pytest.mark.docker, pytest.mark.llm]


@pytest.mark.parametrize("side", ["A", "B"])
def test_golden_mutants_g6_g7(side):
    contract = load(Contract, GOLDEN / f"contract_{side}.json")
    ticket = (GOLDEN / f"ticket_{side}.md").read_text()
    ref = Patch(str(GOLDEN / f"ref_{side}.patch"), "reference", side=side)
    pair = Pair(Seed(**json.loads((GOLDEN / "seed.json").read_text())), PIN,
                contracts={side: contract}, tickets={side: ticket}, references={side: ref},
                graders={side: str(GOLDEN / "graders" / f"test_{side}.py")})

    mutants = make_mutants(contract, ticket, ref, OUT / side)
    g6 = g6_mutants(pair, side, mutants)
    g7 = g7_trace(pair, side, g6)

    summary = {
        "mutants": {m.path: m.requirement_id for m in mutants},
        "killed": {p: len(t) for p, t in g6.detail["killed"].items()},
        "survivors": g6.detail["survivors"],
        "equivalent": g6.detail["equivalent"],
        "invalid": g6.detail["invalid"],
        "survivor_verdicts": {p: c["verdict"] for p, c in g6.detail["survivor_checks"].items()},
        "G6": g6.passed, "G7": g7.passed,
        "missing_kills": g7.detail["missing_kills"],
        "covered_by_equivalent_mutant": g7.detail["covered_by_equivalent_mutant"],
    }
    (OUT / f"summary_{side}.json").write_text(json.dumps(summary, indent=2))
    (OUT / f"g6_{side}.json").write_text(json.dumps(g6.detail, indent=2, default=str))
    assert mutants, "no usable mutant was generated"
    assert g6.passed and g7.passed, json.dumps(summary, indent=2)
