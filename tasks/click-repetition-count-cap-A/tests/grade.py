"""Harbor grading for one click task: a pytest plugin (`-p grade`) and the reward script.

Plugin: writes {node id: passed|failed|skipped} to $GRADE_OUT. A test passes only if setup, call
and teardown all pass and it was not skipped, xfailed or xpassed (the factory sandbox's rule).
Script: `python grade.py <tests dir> <verifier dir>` applies the reward rule and writes reward.txt.
"""
import json
import os
import sys
from pathlib import Path

_seen: dict[str, str] = {}


def pytest_runtest_logreport(report):
    if report.failed:
        _seen[report.nodeid] = "failed"
    elif report.skipped or hasattr(report, "wasxfail"):
        _seen.setdefault(report.nodeid, "skipped")
    elif report.when == "call":
        _seen.setdefault(report.nodeid, "passed")


def pytest_sessionfinish(session):
    if os.environ.get("GRADE_OUT"):
        Path(os.environ["GRADE_OUT"]).write_text(json.dumps(_seen, indent=2, sort_keys=True))


def _load(path: Path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


if __name__ == "__main__":
    tests, out = Path(sys.argv[1]), Path(sys.argv[2])
    seen = {**_load(out / "suite.json"), **_load(out / "feature.json")}
    f2p = json.loads((tests / "fail_to_pass.json").read_text())
    p2p = json.loads((tests / "pass_to_pass.json").read_text())
    broken = [t for t in p2p if seen.get(t) != "passed"]
    passed = [t for t in f2p if seen.get(t) == "passed"]
    reward = 0.0 if broken or not f2p else len(passed) / len(f2p)
    (out / "reward.txt").write_text(f"{reward}\n")
    (out / "report.json").write_text(json.dumps({
        "reward": reward, "fail_to_pass": {t: seen.get(t, "missing") for t in f2p},
        "pass_to_pass_not_passing": {t: seen.get(t, "missing") for t in broken},
        "pass_to_pass_total": len(p2p)}, indent=2))
    print(f"pass_to_pass not passing: {len(broken)}/{len(p2p)}; "
          f"fail_to_pass passing: {len(passed)}/{len(f2p)}; reward {reward}")
