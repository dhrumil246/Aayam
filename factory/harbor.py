"""Harbor 0.25 task directories from exported packages (the Track 1 deliverable). Owner: Heet.

    python -m factory.harbor [packages/click-<id>-<side> ...] [--out tasks]

With no package given, converts every package under packages/. Each task holds instruction.md (the
ticket), task.toml, environment/ (the factory's pinned image), solution/ (the reference patch) and
tests/ (the hidden feature tests, fail_to_pass.json, pass_to_pass.json, test.sh, grade.py).
fail_to_pass: feature tests that fail on base and pass with the reference. pass_to_pass: feature
tests already passing on base plus click's whole suite as it passes on the pin (flaky and
environment-excluded tests left out). Model-free; needs Docker once, to list the passing suite.
"""
from __future__ import annotations

import argparse
import functools
import json
import os
from pathlib import Path

from factory import adapter_click, sandbox
from factory.schema import RepoPin

FILES = Path(__file__).with_name("harbor_files")


def _put(path: Path, text: str) -> None:
    """Write with LF endings: Harbor runs these in Linux, and git's autocrlf would add CRs on Windows."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))
    if path.suffix == ".sh":
        os.chmod(path, 0o755)


def _template(name: str, pin: RepoPin) -> str:
    return (FILES / name).read_text().replace("@SHA@", pin.sha).replace("@BASE_IMAGE@", adapter_click.BASE_IMAGE)


@functools.cache
def _passing_suite(pin_json: str) -> tuple[str, ...]:
    run = sandbox.run_tests(RepoPin(**json.loads(pin_json)), [])
    if run.failed:
        raise SystemExit(f"click's suite fails on the unpatched pin: {sorted(run.failed)[:5]}")
    return tuple(sorted(t for t in run.passed if not adapter_click.is_excluded(t)))


def _toml(name: str, meta: dict, title: str) -> str:
    pin, s = meta["pin"], json.dumps
    return f"""schema_version = "1.4"

[task]
name = {s("aayam/" + name)}
description = {s(title)}
authors = [{{ name = "Team Aayam" }}]
keywords = ["python", "click", "feature", "twin-ticket"]

[metadata]
repository = {s(pin["repo"])}
repository_url = {s("https://github.com/" + pin["repo"])}
base_ref = {s(pin["tag"])}
base_commit = {s(pin["sha"])}
license = "BSD-3-Clause"
license_url = {s(f"https://github.com/{pin['repo']}/blob/{pin['sha']}/LICENSE.txt")}
language = "python"
category = "feature"
twin_task = {s("aayam/" + meta["twin_package"])}
pivot_requirement = {s(meta["pivot_clause"]["text"])}
fail_to_pass = "tests/fail_to_pass.json"
pass_to_pass = "tests/pass_to_pass.json"

[verifier]
timeout_sec = 900.0

[agent]
timeout_sec = 3600.0

[environment]
build_timeout_sec = 900.0
memory_mb = 4096
"""


def write_task(pkg: Path, out_dir: Path) -> Path:
    ev = pkg / "evaluator"
    meta = json.loads((ev / "meta.json").read_text())
    pin = RepoPin(**meta["pin"])
    matrix = json.loads((ev / "evidence" / "matrix.json").read_text())
    if matrix["existing_suite_failed"]:
        raise SystemExit(f"{pkg.name}: the reference breaks click's suite: {matrix['existing_suite_failed']}")
    base, ref = matrix["base"], matrix["reference"]
    if any(s != "passed" for s in ref.values()):
        raise SystemExit(f"{pkg.name}: the reference fails its own feature tests")
    f2p = sorted(t for t in ref if base.get(t) != "passed")
    p2p = sorted(t for t in ref if base.get(t) == "passed") + list(_passing_suite(json.dumps(meta["pin"], sort_keys=True)))

    ticket = (pkg / "task.md").read_text()
    task = out_dir / pkg.name
    _put(task / "instruction.md", ticket)
    _put(task / "task.toml", _toml(pkg.name, meta, ticket.splitlines()[0].lstrip("# ").strip()))
    _put(task / "environment" / "Dockerfile", _template("Dockerfile", pin))
    _put(task / "environment" / "requirements.lock", (adapter_click.ROOT / "docker" / "requirements.lock").read_text())
    _put(task / "solution" / "solution.patch", (ev / "solution.patch").read_text())
    _put(task / "solution" / "solve.sh", _template("solve.sh", pin))
    _put(task / "tests" / "test.sh", _template("test.sh", pin))
    _put(task / "tests" / "grade.py", _template("grade.py", pin))
    _put(task / "tests" / "test_feature.py", (ev / "tests" / "test_feature.py").read_text())
    _put(task / "tests" / "fail_to_pass.json", json.dumps(f2p, indent=2) + "\n")
    _put(task / "tests" / "pass_to_pass.json", json.dumps(p2p, indent=2) + "\n")
    return task


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("packages", nargs="*", type=Path)
    ap.add_argument("--out", type=Path, default=Path("tasks"))
    a = ap.parse_args()
    pkgs = a.packages or sorted(p for p in Path("packages").iterdir() if (p / "evaluator" / "meta.json").exists())
    for pkg in pkgs:
        print(write_task(pkg, a.out))


if __name__ == "__main__":
    main()
