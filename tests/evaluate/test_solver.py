import pytest

from factory.evaluate import diagnose, solver

EDIT = {"edits": [{"path": "src/click/core.py", "old": "x = 1\n", "new": "x = 2\n"}]}


@pytest.fixture
def fake_repo(monkeypatch):
    monkeypatch.setattr(solver, "source_files", lambda pin: ["src/click/core.py", "src/click/types.py"])
    monkeypatch.setattr(solver, "_git", lambda pin, *a: "x = 1\ny = 1\n")


def test_to_diff_is_a_git_style_unified_diff():
    diff = solver.to_diff({"src/click/core.py": "x = 1\ny = 1\n"}, EDIT["edits"])
    assert diff.splitlines()[:2] == ["--- a/src/click/core.py", "+++ b/src/click/core.py"]
    assert "-x = 1" in diff and "+x = 2" in diff


@pytest.mark.parametrize("edits, msg", [
    ([{"path": "src/click/core.py", "old": "missing", "new": ""}], "exactly once"),
    ([{"path": "src/click/other.py", "old": "x", "new": "y"}], "bad edit"),
    ([], "change nothing"),
])
def test_to_diff_rejects_bad_edits(edits, msg):
    with pytest.raises(ValueError, match=msg):
        solver.to_diff({"src/click/core.py": "x = 1\n"}, edits)


def test_blind_solve_prompt_hygiene(pair, fake_llm, fake_sandbox, fake_repo, tmp_path):
    fake_llm["replies"] = [{"files": ["src/click/core.py", "not/a/file.py"]}, EDIT]
    p = solver.blind_solve(pair.tickets["A"], pair.pin, "m1", tmp_path / "m1_A.patch")
    assert (p.kind, p.model) == ("solver", "m1")
    assert "### src/click/core.py" in fake_llm["prompts"][1] and "not/a/file.py" not in fake_llm["prompts"][1]
    for prompt in fake_llm["prompts"]:
        assert pair.tickets["A"].splitlines()[0] in prompt
        assert pair.seed.pair_id not in prompt and "twin" not in prompt and "test_new__" not in prompt
    assert fake_sandbox["calls"] == [("m1_A.patch", None)]  # click's existing suite ran on the patch


def test_apply_failure_retries_with_the_error_then_gives_up(pair, fake_llm, fake_sandbox, fake_repo, tmp_path):
    fake_sandbox["applies"] = False
    fake_llm["replies"] = [{"files": ["src/click/core.py"]}] + [EDIT] * solver.MAX_ITERATIONS
    p = solver.blind_solve(pair.tickets["A"], pair.pin, "m1", tmp_path / "m1_A.patch")
    assert "bad hunk" in fake_llm["prompts"][2] and "Attempt 2" in fake_llm["prompts"][2]
    assert len(fake_llm["prompts"]) == 1 + solver.MAX_ITERATIONS and p.model == "m1"
    assert diagnose.diagnose(pair, "A", p)["verdict"] == "solver_failed_to_build"


def test_bad_edits_go_back_to_the_model(pair, fake_llm, fake_sandbox, fake_repo, tmp_path):
    bad = {"edits": [{"path": "src/click/core.py", "old": "nope", "new": "x"}]}
    fake_llm["replies"] = [{"files": ["src/click/core.py"]}, bad, EDIT]
    path, error = solver.write_patch("task", pair.pin, tmp_path / "p.patch", role="solver")
    assert error is None and "exactly once" in fake_llm["prompts"][2]


@pytest.mark.parametrize("text, expected", [
    ('{"edits": [{"path": "a", "old": "x", "new": "y"}]}', [{"path": "a", "old": "x", "new": "y"}]),
    ('Sure:\n```json\n{"edits": []}\n```\n', []),
    ("--- a/src/click/core.py\n+++ b/src/click/core.py\n@@ -1 +1 @@\n-x\n+y\n", None),
    ('```diff\n--- a/x\n```', None),
    ('{"files": ["x"]}', None),
    # Haiku 5.5 on a real pair: raw newlines inside the code strings
    ('```json\n{"edits": [{"path": "a", "old": "def f(\n    x)", "new": "y"}]}\n```', [{"path": "a", "old": "def f(\n    x)", "new": "y"}]),
])
def test_edits_from_reply(text, expected):
    assert solver.edits_from_reply(text) == expected


def test_unparseable_reply_goes_back_to_the_model(pair, fake_llm, fake_sandbox, fake_repo, tmp_path):
    """A reply that is still not JSON after llm_json's own retry is a failed attempt, not a crash."""
    fake_llm["replies"] = [{"files": ["src/click/core.py"]}, '{"edits": [', '{"edits": [{"pa', EDIT]
    path, error = solver.write_patch("task", pair.pin, tmp_path / "p.patch", role="solver")
    assert error is None and "not valid JSON" in fake_llm["prompts"][3]


def test_unparseable_file_pick_falls_back_to_core(pair, fake_llm, fake_sandbox, fake_repo, tmp_path):
    fake_llm["replies"] = ["{\"files\": [", "nope", EDIT]
    path, error = solver.write_patch("task", pair.pin, tmp_path / "p.patch", role="solver")
    assert error is None and "### src/click/core.py" in fake_llm["prompts"][2]
