"""Shared fixtures for evaluate tests: the golden pair, a fake model and a fake sandbox."""
import json
from pathlib import Path

import pytest

from factory import llm, sandbox
from factory.schema import Assertion, Contract, Pair, Patch, RepoPin, Seed, TestRun, load

GOLDEN = Path(__file__).resolve().parents[2] / "fixtures" / "golden"
EXPECT = {"A": [Assertion("R4", "usage error", "outcome.exit_code == 2"),
                Assertion("R4", "names both", "'--json' in outcome.output and '--yaml' in outcome.output")],
          "B": [Assertion("R4", "no error", "outcome.exit_code == 0"),
                Assertion("R4", "last wins", "'fmt=yaml' in outcome.output")]}


def golden_pair() -> Pair:
    seed = json.loads((GOLDEN / "seed.json").read_text())
    return Pair(
        seed=Seed(**{k: seed[k] for k in Seed.__dataclass_fields__}),
        pin=RepoPin("pallets/click", "8.5.1", "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"),
        contracts={s: load(Contract, GOLDEN / f"contract_{s}.json") for s in "AB"},
        tickets={s: (GOLDEN / f"ticket_{s}.md").read_text() for s in "AB"},
        references={s: Patch(str(GOLDEN / f"ref_{s}.patch"), "reference", side=s) for s in "AB"},
        graders={s: str(GOLDEN / "graders" / f"test_{s}.py") for s in "AB"},
        expectations={s: list(EXPECT[s]) for s in "AB"},
        status="accepted",
    )


@pytest.fixture
def pair() -> Pair:
    return golden_pair()


@pytest.fixture
def fake_llm(monkeypatch, tmp_path):
    """Replace the provider call; record prompts and serve queued replies (dicts become JSON) in order."""
    monkeypatch.setenv("FACTORY_RUNS", str(tmp_path / "runs"))
    monkeypatch.delenv("FACTORY_OFFLINE", raising=False)
    state = {"prompts": [], "replies": []}

    def _call(prompt, model):
        state["prompts"].append(prompt)
        reply = state["replies"].pop(0)
        return (reply if isinstance(reply, str) else json.dumps(reply)), 1, 1

    monkeypatch.setattr(llm, "_call", _call)
    return state


@pytest.fixture
def fake_sandbox(monkeypatch):
    """`grades[(patch file name, grader file name)]` -> TestRun; unknown pairs pass one test."""
    state = {"grades": {}, "calls": [], "applies": True}

    def run_tests(pin, patches, test_files=None, **kw):
        key = (Path(patches[0]).name if patches else None, Path(test_files[0]).name if test_files else None)
        state["calls"].append(key)
        return state["grades"].get(key) or TestRun(["t.py::test_preserved__R1__x"], {}, "log")

    monkeypatch.setattr(sandbox, "run_tests", run_tests)
    monkeypatch.setattr(sandbox, "apply_check", lambda pin, p: (state["applies"], "" if state["applies"] else "bad hunk"))
    return state


@pytest.fixture
def failing():
    """failing(*test_ids) -> a TestRun where those tests fail with an assertion."""
    return lambda *ids: TestRun(["t.py::test_preserved__R1__x"], {i: "assertion" for i in ids}, "log")
