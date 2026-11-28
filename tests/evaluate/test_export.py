import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from factory import export, sandbox, worker
from factory.schema import Outcome, TestRun

HELDOUT = Path(__file__).resolve().parents[2] / "fixtures" / "golden" / "heldout"
# Deterministic stand-ins for Docker, shared by the parent test and the replay subprocess.
FAKES = '''
from factory import sandbox, worker
from factory.schema import Outcome, TestRun
sandbox.run_tests = lambda pin, patches, test_files=None, **kw: TestRun(
    ["_feature_tests/test_feature.py::test_new__R4__pivot_probe"], {}, "log")
worker.fresh_call = lambda pin, patch, app, inv: Outcome(2, "Error: '--json' cannot be used together with '--yaml'.")
'''


@pytest.fixture
def runs(pair, tmp_path, monkeypatch):
    """A runs/ dir whose state.json records one mutant, the held-out patches and a solver patch."""
    root = tmp_path / "runs"
    monkeypatch.setenv("FACTORY_RUNS", str(root))
    patches = root / pair.seed.pair_id / "patches"
    (patches / "mutants_A").mkdir(parents=True)
    (patches / "solver").mkdir()
    (patches / "mutants_A" / "R4_1.patch").write_text("diff")
    (patches / "solver" / "m1_A.patch").write_text("diff")
    state = {
        "mutants": {"A": [{"path": str(patches / "mutants_A" / "R4_1.patch"), "kind": "mutant", "requirement_id": "R4"}]},
        "heldout": {"A": [{"path": str(HELDOUT / f"wrong_A_{i}.patch"), "kind": "heldout_wrong"} for i in (1, 2, 3)]},
        "valid_alt": {"A": {"path": str(HELDOUT / "valid_alt_A.patch"), "kind": "valid_alt"},
                      "B": {"path": str(HELDOUT / "valid_alt_B.patch"), "kind": "valid_alt"}},
        "solver": {"m1:A": {"patch": {"path": str(patches / "solver" / "m1_A.patch"), "kind": "solver", "model": "m1"},
                            "diagnosis": {"verdict": "pass"}}},
    }
    (root / pair.seed.pair_id / "state.json").write_text(json.dumps(state))
    (root / "costs.jsonl").write_text(json.dumps({"pair_id": pair.seed.pair_id, "usd": 0.5}) + "\n")
    return root


@pytest.fixture
def exported(pair, runs, tmp_path, monkeypatch):
    monkeypatch.setattr(sandbox, "run_tests", lambda pin, patches, test_files=None, **kw: TestRun(
        ["_feature_tests/test_feature.py::test_new__R4__pivot_probe"], {}, "log"))
    monkeypatch.setattr(worker, "fresh_call", lambda pin, patch, app, inv: Outcome(
        2, "Error: '--json' cannot be used together with '--yaml'."))
    written = export.export_pair(pair, tmp_path / "out" / "packages")
    return {p.name: p for p in written}


def test_export_layout(pair, exported):
    pkg = exported["click-conflict-format-flags-A"]
    public = [p for p in pkg.rglob("*") if p.is_file() and p.relative_to(pkg).parts[0] not in ("env", "evaluator")]
    assert public == [pkg / "task.md"]
    task = (pkg / "task.md").read_text()
    assert pair.seed.pair_id not in task and "twin" not in task.lower()
    assert pair.contracts["B"].pivot().text not in task
    meta = json.loads((pkg / "evaluator" / "meta.json").read_text())
    assert meta["pair_id"] == pair.seed.pair_id and meta["twin_package"] == "click-conflict-format-flags-B"
    assert meta["pivot_clause"]["id"] == "R4" and meta["cost_usd"] == 0.5
    assert (pkg / "env" / "Dockerfile").read_text().count("@sha256:") == 1
    assert exported["conflict-format-flags.json"].parent.name == "pairs"


def test_export_bundles_patches(exported):
    ev = exported["click-conflict-format-flags-A"] / "evaluator"
    names = {str(p.relative_to(ev / "patches")).replace("\\", "/") for p in (ev / "patches").rglob("*.patch")}
    assert names == {"mutants/R4_1.patch", "solver/m1_A.patch", "twin_reference.patch", "heldout/valid_alt_A.patch",
                     *(f"heldout/wrong_A_{i}.patch" for i in (1, 2, 3))}
    assert os.access(ev / "replay.sh", os.X_OK) and "FACTORY_OFFLINE=1" in (ev / "replay.sh").read_text()
    probe = json.loads((ev / "evidence" / "probe.json").read_text())
    assert all(c["ok"] for c in probe["checks"]["reference"])  # the fake outcome meets ticket A's assertions
    trace = json.loads((ev / "evidence" / "trace.json").read_text())
    assert trace["R4"]["tests"] == ["_feature_tests/test_feature.py::test_new__R4__pivot_probe"]


def test_replay_matches_then_names_a_tampered_file(exported):
    pkg = exported["click-conflict-format-flags-A"]
    assert export.replay(pkg) == {"matches": True, "diffs": []}
    probe = pkg / "evaluator" / "evidence" / "probe.json"
    data = json.loads(probe.read_text())
    data["outcomes"]["reference"]["exit_code"] = 0
    probe.write_text(json.dumps(data))
    result = export.replay(pkg)
    assert not result["matches"] and [d["file"] for d in result["diffs"]] == ["evidence/probe.json"]


def test_replay_never_imports_llm(exported):
    pkg = exported["click-conflict-format-flags-A"]
    code = ('import sys; sys.modules["factory.llm"] = None\n' + FAKES +
            f'from factory import export\nprint(export.replay(r"{pkg}")["matches"])\n'
            'assert "factory.validate.expect" not in sys.modules')
    env = {k: v for k, v in os.environ.items() if k != "FACTORY_API_KEY"}
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "True"


@pytest.mark.docker
def test_replay_offline(pair, runs, tmp_path, monkeypatch):
    """Real Docker run: export the golden pair, then replay with no key, offline and no model cache."""
    written = export.export_pair(pair, tmp_path / "packages")
    pkg = written[0]
    monkeypatch.delenv("FACTORY_API_KEY", raising=False)
    monkeypatch.setenv("FACTORY_OFFLINE", "1")
    assert not (runs / "llm_cache").exists()
    result = export.replay(pkg)
    assert result["matches"], result["diffs"]
    probe = pkg / "evaluator" / "evidence" / "probe.json"
    data = json.loads(probe.read_text())
    data["outcomes"]["reference"]["exit_code"] += 1
    probe.write_text(json.dumps(data))
    result = export.replay(pkg)
    assert not result["matches"] and result["diffs"][0]["file"] == "evidence/probe.json"
