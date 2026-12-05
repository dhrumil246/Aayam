from pathlib import Path

import pytest

from factory.evaluate import diagnose
from factory.schema import Finding, Invocation, Outcome, Patch, TestRun

FINDING = Finding(Invocation(["--yaml", "--json"]), Outcome(2, "Error: '--yaml' and '--json'"), Outcome(0, "fmt=json"))


@pytest.fixture
def solver_patch(tmp_path):
    p = tmp_path / "m1_A.patch"
    p.write_text("--- a/src/click/core.py\n+++ b/src/click/core.py\n")
    return Patch(str(p), "solver", model="m1")


@pytest.fixture
def grader_fails(fake_sandbox, monkeypatch, failing):
    fake_sandbox["grades"]["m1_A.patch", "test_A.py"] = failing("t.py::test_new__R4__conflict_errors_in_either_order")
    monkeypatch.setattr(diagnose.search, "diff_search", lambda *a, **k: [FINDING])
    return fake_sandbox


def test_pass(pair, fake_sandbox, solver_patch):
    assert diagnose.diagnose(pair, "A", solver_patch)["verdict"] == "pass"


def test_solver_mistake(pair, grader_fails, fake_llm, solver_patch):
    fake_llm["replies"] = [{"ticket_decides": True, "allowed_1": True, "allowed_2": False, "rationale": "R4"}]
    d = diagnose.diagnose(pair, "A", solver_patch)
    assert d["verdict"] == "solver_mistake" and d["finding"]["invocation"]["argv"] == ["--yaml", "--json"]


def test_grader_mistake_names_the_failing_test(pair, grader_fails, fake_llm, solver_patch):
    fake_llm["replies"] = [{"ticket_decides": True, "allowed_1": True, "allowed_2": True, "rationale": "both ok"}]
    d = diagnose.diagnose(pair, "A", solver_patch)
    assert d["verdict"] == "grader_mistake" and "test_new__R4__conflict_errors_in_either_order" in d["suggested_fix"]


def test_ambiguous_ticket_offers_both_fixes(pair, grader_fails, fake_llm, solver_patch):
    fake_llm["replies"] = [{"ticket_decides": False, "allowed_1": True, "allowed_2": True, "rationale": "silent",
                            "missing_clause": "Repeated flags count once."}]
    d = diagnose.diagnose(pair, "A", solver_patch)
    assert d["verdict"] == "ambiguous_ticket"
    assert "add clause: Repeated flags count once." in d["suggested_fix"] and "accept either outcome" in d["suggested_fix"]


def test_judge_prompt_hides_grader_and_reference(pair, grader_fails, fake_llm, solver_patch):
    fake_llm["replies"] = [{"ticket_decides": True, "allowed_1": True, "allowed_2": False}]
    diagnose.diagnose(pair, "A", solver_patch)
    (prompt,) = fake_llm["prompts"]
    assert pair.tickets["A"] in prompt and '["--yaml", "--json"]' in prompt and "fmt=json" in prompt
    assert pair.contracts["A"].demo_app in prompt  # what the call runs; written from the ticket, not the reference
    grader_lines = [line for line in Path(pair.graders["A"]).read_text().splitlines() if line.startswith("def test_")]
    ref_lines = [line for line in Path(pair.references["A"].path).read_text().splitlines() if line.startswith("+ ")]
    for leaked in grader_lines + ref_lines + ["test_new__"]:
        assert leaked not in prompt


def test_crash_on_import_is_failed_to_build(pair, fake_sandbox, solver_patch):
    fake_sandbox["grades"]["m1_A.patch", "test_A.py"] = TestRun([], {"_feature_tests/test_A.py": "collection"}, "log")
    assert diagnose.diagnose(pair, "A", solver_patch)["verdict"] == "solver_failed_to_build"


def test_no_disagreeing_input_trusts_the_grader(pair, grader_fails, monkeypatch, solver_patch):
    monkeypatch.setattr(diagnose.search, "diff_search", lambda *a, **k: [])
    d = diagnose.diagnose(pair, "A", solver_patch)
    assert d["verdict"] == "solver_mistake" and d["finding"] is None
