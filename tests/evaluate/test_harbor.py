import json
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from factory import harbor, sandbox
from factory.schema import TestRun

PKG = Path(__file__).resolve().parents[2] / "packages" / "click-conflict-xor-group-B"
SUITE = ["tests/test_basic.py::test_basic_functionality", "tests/test_options.py::test_prefixes"]


@pytest.fixture
def task(tmp_path, monkeypatch):
    harbor._passing_suite.cache_clear()
    monkeypatch.setattr(sandbox, "run_tests", lambda pin, patches, test_files=None, **kw: TestRun(SUITE, {}, "log"))
    return harbor.write_task(PKG, tmp_path)


def test_task_layout_and_test_lists(task):
    matrix = json.loads((PKG / "evaluator" / "evidence" / "matrix.json").read_text())
    f2p = json.loads((task / "tests" / "fail_to_pass.json").read_text())
    p2p = json.loads((task / "tests" / "pass_to_pass.json").read_text())
    assert f2p and all(matrix["base"][t] != "passed" and "::test_new__" in t for t in f2p)
    assert [t for t in p2p if t.startswith("_feature_tests/")] == [t for t in matrix["base"] if matrix["base"][t] == "passed"]
    assert p2p[-len(SUITE):] == SUITE
    config = tomllib.loads((task / "task.toml").read_text())
    assert config["task"]["name"] == "aayam/click-conflict-xor-group-B"
    assert config["metadata"]["base_commit"] == json.loads((PKG / "evaluator" / "meta.json").read_text())["pin"]["sha"]
    assert (task / "instruction.md").read_text() == (PKG / "task.md").read_text()


def test_task_files_are_lf_and_templated(task):
    for f in task.rglob("*"):
        if f.is_file():
            data = f.read_bytes()
            assert b"\r\n" not in data and b"@SHA@" not in data and b"@BASE_IMAGE@" not in data, f


def _grade(tmp_path, f2p, p2p, seen):
    (tmp_path / "fail_to_pass.json").write_text(json.dumps(f2p))
    (tmp_path / "pass_to_pass.json").write_text(json.dumps(p2p))
    (tmp_path / "suite.json").write_text(json.dumps(seen))
    subprocess.run([sys.executable, str(harbor.FILES / "grade.py"), str(tmp_path), str(tmp_path)], check=True)
    return float((tmp_path / "reward.txt").read_text())


def test_reward_rule(tmp_path):
    seen = {"f1": "passed", "f2": "failed", "p1": "passed"}
    assert _grade(tmp_path, ["f1", "f2"], ["p1"], seen) == 0.5
    assert _grade(tmp_path, ["f1", "f2"], ["p1", "p_missing"], seen) == 0.0  # a missing regression test fails
    assert _grade(tmp_path, ["f1"], ["p1"], {**seen, "f1": "skipped"}) == 0.0
