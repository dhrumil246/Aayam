"""Task 4, step 3: model-written graders for the golden contracts pass G1-G4.

Needs Docker and a model (llm marker). The generated graders are kept in
runs/grader_golden/ (gitignored) for inspection. Expectations come from each
ticket via derive_expectations; write_grader sees the contract and ticket only.

Like the pipeline, a G1/G2/G3 failure gets up to two repair_grader attempts,
fed the gate as JSON {gate, detail, findings}; the report records how many
were needed.
"""
import json
import shutil
from pathlib import Path

import pytest

from factory import gates_basic
from factory.adapter_click import PIN
from factory.schema import Contract, Pair, Patch, Seed, load
from factory.validate.expect import derive_expectations
from factory.validate.grader import repair_grader, write_grader

MAX_REPAIRS = 2  # same as the pipeline

GOLDEN = Path(__file__).resolve().parents[2] / "fixtures" / "golden"
OUT = Path("runs") / "grader_golden"

pytestmark = [pytest.mark.docker, pytest.mark.llm]


@pytest.mark.parametrize("side", ["A", "B"])
def test_generated_grader_passes_g1_to_g4(side):
    contract = load(Contract, GOLDEN / f"contract_{side}.json")
    ticket = (GOLDEN / f"ticket_{side}.md").read_text()
    assertions = derive_expectations(ticket, contract.probe, contract.pivot().id, demo_app=contract.demo_app)
    assert assertions, "ticket determines nothing about the probe?"

    OUT.mkdir(parents=True, exist_ok=True)
    path = write_grader(contract, ticket, assertions, OUT / f"test_{side}.py")

    pair = Pair(Seed(**json.loads((GOLDEN / "seed.json").read_text())), PIN,
                contracts={side: contract}, tickets={side: ticket},
                references={side: Patch(str(GOLDEN / f"ref_{side}.patch"), "reference", side=side)},
                graders={side: path})
    shutil.copy(path, OUT / f"test_{side}.initial.txt")  # the first draft, before any repair

    def run_gates():
        return [gates_basic.g1_fail_before(pair, side), gates_basic.g2_pass_after(pair, side),
                gates_basic.g3_stability(pair, side, n=3), gates_basic.g4_public_api(path)]

    repairs = []
    gates = run_gates()
    while (bad := next((g for g in gates if not g.passed), None)) and len(repairs) < MAX_REPAIRS:
        repairs.append(bad.gate)
        failure = json.dumps({"gate": bad.gate, "detail": bad.detail, "findings": []}, default=str)
        repair_grader(contract, ticket, path, failure, [])
        gates = run_gates()

    report = {"repairs": repairs, **{g.gate: {"passed": g.passed, "detail": g.detail} for g in gates}}
    (OUT / f"gates_{side}.json").write_text(json.dumps(report, indent=2, default=str))
    shutil.copy(path, OUT / f"test_{side}.final.txt")
    failed = {g.gate: g.detail for g in gates if not g.passed}
    assert not failed, json.dumps({"repairs": repairs, **failed}, indent=2, default=str)[:3000]
