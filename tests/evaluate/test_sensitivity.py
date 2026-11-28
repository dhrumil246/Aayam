from pathlib import Path

import pytest

from factory import worker
from factory.evaluate import sensitivity
from factory.schema import Outcome

ERROR = Outcome(2, "Error: '--json' cannot be used together with '--yaml'.")
LAST_WINS = Outcome(0, "fmt=yaml verbose=False")
PIVOT_FAIL = {"A": "t.py::test_new__R4__conflict_errors", "B": "t.py::test_new__R4__last_wins"}


@pytest.fixture
def solved(pair, fake_sandbox, monkeypatch, tmp_path):
    """Saved solver patches for both sides, and a fake probe run keyed by patch file name."""
    monkeypatch.setenv("FACTORY_RUNS", str(tmp_path / "runs"))
    folder = tmp_path / "runs" / pair.seed.pair_id / "patches" / "solver"
    folder.mkdir(parents=True)
    for s in "AB":
        (folder / f"m1_{s}.patch").write_text("diff")
    probe = {"m1_A.patch": ERROR, "m1_B.patch": LAST_WINS}
    monkeypatch.setattr(worker, "fresh_call", lambda pin, patch, app, inv: probe[Path(patch).name])
    return {"grades": fake_sandbox["grades"], "probe": probe}


def _cross_fail(solved, failing):
    for p, g in (("A", "B"), ("B", "A")):
        solved["grades"][f"m1_{p}.patch", f"test_{g}.py"] = failing(PIVOT_FAIL[g])


def test_diagonal(pair, solved, failing):
    _cross_fail(solved, failing)
    row = sensitivity.score_pair(pair, "m1")
    assert row["label"] == "diagonal" and row["pivot_pass"] == {"A": True, "B": True}


def test_same_outcome_names_the_ticket_it_matches(pair, solved, failing):
    _cross_fail(solved, failing)
    solved["probe"]["m1_A.patch"] = LAST_WINS
    row = sensitivity.score_pair(pair, "m1")
    assert row["label"] == "same_outcome" and row["matches_ticket"] == "B"


def test_shared_failure_is_excluded_from_pivot_rates(pair, solved, failing):
    solved["grades"]["m1_A.patch", "test_A.py"] = failing("t.py::test_new__R2__single_option")
    result = sensitivity.sensitivity([pair], "m1")
    assert result["pairs"][0]["label"] == "shared_fail"
    assert result["excluded_shared_fail"] == [pair.seed.pair_id]
    assert result["rates"] == {"shared_pass": 0.0, "pivot_pass": None, "same_outcome": None}


def test_both_pass_flags_the_graders(pair, solved):
    row = sensitivity.score_pair(pair, "m1")  # every grade passes by default
    assert row["label"] == "both_pass" and row["note"] == "investigate graders"


def test_rates(pair, solved, failing):
    _cross_fail(solved, failing)
    assert sensitivity.sensitivity([pair], "m1")["rates"] == {"shared_pass": 1.0, "pivot_pass": 1.0, "same_outcome": 0.0}


@pytest.mark.llm
@pytest.mark.docker
def test_golden_pair_one_model(pair, tmp_path, monkeypatch):
    """Real run: blind-solve both golden tickets with one model and score them."""
    import os
    monkeypatch.setenv("FACTORY_RUNS", str(tmp_path / "runs"))
    result = sensitivity.sensitivity([pair], os.environ.get("FACTORY_MODEL_SOLVER") or os.environ.get("FACTORY_MODEL_DEFAULT", "claude-sonnet-5-5"))
    print(result["rates"], result["pairs"][0]["label"])
    assert result["pairs"][0]["label"] in {"diagonal", "same_outcome", "shared_fail", "both_pass", "pivot_miss"}
