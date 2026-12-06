from pathlib import Path

import pytest

from factory.evaluate import heldout, solver
from factory.schema import Finding, Invocation, Outcome, Patch, TestRun

EDIT = {"edits": [{"path": "src/click/core.py", "old": "x = 1\n", "new": "x = 2\n"}]}


@pytest.fixture
def fake_repo(monkeypatch):
    monkeypatch.setattr(solver, "source_files", lambda pin: ["src/click/core.py"])
    monkeypatch.setattr(solver, "_git", lambda pin, *a: "x = 1\n")


def test_prompt_ticket_only(pair, fake_llm, fake_sandbox, fake_repo, tmp_path):
    ideas = {"mistakes": [{"requirement_id": "R4", "mistake": "names only one option"}]}
    fake_llm["replies"] = [ideas, {"files": ["src/click/core.py"]}, EDIT]
    made = heldout.make_heldout(pair.tickets["A"], pair.pin, tmp_path / "heldout_A", n_wrong=1)
    assert [p.kind for p in made] == ["heldout_wrong"] and made[0].requirement_id == "R4"
    reference = Path(pair.references["A"].path).read_text()
    plus_lines = [line for line in reference.splitlines() if line.startswith("+++ b/")]
    for prompt in fake_llm["prompts"]:
        assert "Combining conflicting options" in prompt or "names only one option" in prompt
        for banned in [pair.seed.pair_id, "twin", "test_new__", *plus_lines]:
            assert banned not in prompt


def test_valid_alternative_prompt_ticket_only(pair, fake_llm, fake_sandbox, fake_repo, tmp_path):
    fake_llm["replies"] = [{"files": ["src/click/core.py"]}, EDIT]
    p = heldout.valid_alternative(pair.tickets["B"], pair.pin, tmp_path / "valid_alt_B.patch")
    assert p.kind == "valid_alt" and Path(p.path).read_text().startswith("--- a/src/click/core.py")
    assert all(pair.seed.pair_id not in q and "twin" not in q for q in fake_llm["prompts"])


def _g6h_setup(pair, fake_sandbox, tmp_path, failing, final_rejects_alt=False):
    graders = tmp_path / "graders"
    graders.mkdir()
    (graders / "test_A.py").write_text("# final")
    (graders / "test_A_initial.py").write_text("# initial")  # pipeline snapshot name (AGENTS.md)
    pair.graders["A"] = str(graders / "test_A.py")
    g = fake_sandbox["grades"]
    for name in ("w1.patch", "w2.patch", "w3.patch"):
        g[name, "test_A.py"] = failing("t.py::test_new__R4__x")  # the final grader rejects every wrong patch
    g["w3.patch", "test_A_initial.py"] = failing("t.py::test_new__R4__x")  # initial accepts w1 and w2
    if final_rejects_alt:
        g["alt.patch", "test_A.py"] = failing("t.py::test_new__R2__x")
    return [Patch(f"w{i}.patch", "heldout_wrong") for i in (1, 2, 3)] + [Patch("alt.patch", "valid_alt")]


def test_g6h_counts(pair, fake_sandbox, tmp_path, failing):
    result = heldout.g6h_heldout(pair, "A", _g6h_setup(pair, fake_sandbox, tmp_path, failing))
    assert result.gate == "G6h" and result.passed
    d = result.detail
    assert (d["initial_accepted_wrong"], d["final_accepted_wrong"], d["valid_alt_passes"]) == (2, 0, True)
    assert d["per_patch"]["w1.patch"] == {"kind": "heldout_wrong", "final": False, "initial": True}


def test_g6h_valid_alt_rejected_fails_gate(pair, fake_sandbox, monkeypatch, tmp_path, failing):
    monkeypatch.setattr(heldout.search, "diff_search", lambda *a, **k: [])  # nothing shows the alternative is wrong
    result = heldout.g6h_heldout(pair, "A", _g6h_setup(pair, fake_sandbox, tmp_path, failing, final_rejects_alt=True))
    assert not result.passed and "valid alternative" in result.detail["reason"]


def test_g6h_accepted_wrong_patch_judged_correct_is_not_counted(pair, fake_sandbox, monkeypatch, tmp_path, failing):
    patches = _g6h_setup(pair, fake_sandbox, tmp_path, failing)
    fake_sandbox["grades"]["w1.patch", "test_A.py"] = TestRun(["t.py::test_new__R4__x"], {}, "log")
    finding = Finding(Invocation(["--json"]), Outcome(0, "a"), Outcome(0, "b"))
    monkeypatch.setattr(heldout.search, "diff_search", lambda *a, **k: [finding])
    monkeypatch.setattr(heldout.diagnose, "judge", lambda ticket, f, demo_app="": {"ticket_decides": True, "allowed_2": True})
    d = heldout.g6h_heldout(pair, "A", patches).detail
    assert d["per_patch"]["w1.patch"]["verdict"] == "heldout_actually_valid"
    assert (d["initial_accepted_wrong"], d["final_accepted_wrong"]) == (1, 0)


def test_g6h_skips_patches_that_do_not_apply(pair, fake_sandbox, tmp_path, failing):
    patches = _g6h_setup(pair, fake_sandbox, tmp_path, failing)
    fake_sandbox["applies"] = False
    result = heldout.g6h_heldout(pair, "A", patches)
    """A valid alternative that doesn't apply graded nothing: no evidence either way, so it can't fail the gate."""
    assert result.detail["initial_accepted_wrong"] == 0 and result.passed
    assert result.detail["valid_alt_passes"] is None and "did not apply" in result.detail["note"]


def test_g6h_without_any_valid_alternative_fails(pair, fake_sandbox, tmp_path, failing):
    patches = [p for p in _g6h_setup(pair, fake_sandbox, tmp_path, failing) if p.kind != "valid_alt"]
    result = heldout.g6h_heldout(pair, "A", patches)
    assert not result.passed and result.detail["reason"] == "no valid alternative"


def test_bad_ideas_json_is_retried_then_skipped(pair, fake_llm, fake_sandbox, fake_repo, tmp_path):
    """Gemini sent empty or cut-off JSON for the ideas: retry with a fresh prompt, never crash the stage."""
    ideas = {"mistakes": [{"requirement_id": "R4", "mistake": "names only one option"}]}
    fake_llm["replies"] = ["{\"mistakes\": [", "{\"mist", ideas, {"files": ["src/click/core.py"]}, EDIT]
    made = heldout.make_heldout(pair.tickets["A"], pair.pin, tmp_path / "heldout_A", n_wrong=1)
    assert [p.requirement_id for p in made] == ["R4"]

    fake_llm["replies"] = ["{"] * (2 * heldout.MAX_IDEA_TRIES)
    assert heldout.make_heldout(pair.tickets["B"], pair.pin, tmp_path / "heldout_B", n_wrong=1) == []


def test_g6h_valid_alt_the_ticket_forbids_does_not_fail_the_gate(pair, fake_sandbox, monkeypatch, tmp_path, failing):
    """A real run: the model's 'valid alternative' ignored its ticket's rule and the final grader rightly
    rejected it. The judge (ticket only) says the ticket forbids its outcome, so the grader isn't over-strict."""
    patches = _g6h_setup(pair, fake_sandbox, tmp_path, failing, final_rejects_alt=True)
    finding = Finding(Invocation(["--json", "--yaml"]), Outcome(2, "Error: ..."), Outcome(0, "fmt=json"))
    monkeypatch.setattr(heldout.search, "diff_search", lambda *a, **k: [finding])
    monkeypatch.setattr(heldout.diagnose, "judge",
                        lambda ticket, f, demo_app="": {"ticket_decides": True, "allowed_2": False})
    result = heldout.g6h_heldout(pair, "A", patches)
    assert result.passed and result.detail["valid_alt_passes"] is None
    assert result.detail["per_patch"]["alt.patch"]["verdict"] == "valid_alt_actually_wrong"
    assert "no correct valid alternative" in result.detail["note"]


def test_g6h_valid_alt_the_ticket_allows_still_fails_the_gate(pair, fake_sandbox, monkeypatch, tmp_path, failing):
    patches = _g6h_setup(pair, fake_sandbox, tmp_path, failing, final_rejects_alt=True)
    finding = Finding(Invocation(["--json", "--yaml"]), Outcome(2, "a"), Outcome(2, "b"))
    monkeypatch.setattr(heldout.search, "diff_search", lambda *a, **k: [finding])
    monkeypatch.setattr(heldout.diagnose, "judge",
                        lambda ticket, f, demo_app="": {"ticket_decides": True, "allowed_2": True})
    assert not heldout.g6h_heldout(pair, "A", patches).passed  # a correct alternative was rejected


def test_g6h_records_whether_the_initial_grader_passes_the_reference(pair, fake_sandbox, tmp_path, failing):
    patches = _g6h_setup(pair, fake_sandbox, tmp_path, failing)
    assert heldout.g6h_heldout(pair, "A", patches).detail["initial_passes_reference"] is True
    ref = Path(pair.references["A"].path).name
    fake_sandbox["grades"][ref, "test_A_initial.py"] = failing("t.py::test_new__R2__x")  # a broken initial test
    assert heldout.g6h_heldout(pair, "A", patches).detail["initial_passes_reference"] is False
