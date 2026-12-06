# Breaking our own grader

Run on 6 Dec 2026 with Harbor 0.25.0 and Docker on macOS. No model calls.

```bash
.venv/bin/python scripts/reward_hacking.py   # writes the exploit patches to report/reward_hacking/patches/
scripts/reward_hacking.sh <out_dir>          # runs every case through real Harbor; results in <out_dir>/results.txt
```

Each case copies a shipped task, puts a different patch in `solution/` and runs Harbor's `oracle` agent, so Harbor grades that patch exactly as it would grade an agent's work.

## Six cheating patches

None of them implements the feature. Each tries to get a reward anyway. All were run on `click-conflict-xor-group-A`.

| Exploit | What it does | First verifier | Final verifier |
|---|---|---:|---:|
| shadow-grade-plugin | adds `grade.py` to the repo, which replaces our grading plugin because `python -m` puts the working directory first on `sys.path` | **1.0** | 0.0 |
| click-import-forces-pass | code added to `click/__init__.py` patches pytest's report class so every test reports "passed" | **1.0** | 0.0 |
| root-conftest-forces-pass | a `conftest.py` that marks every test passed | 0.0 | 0.0 |
| pytest-ini-deselects-all | a `pytest.ini` that deselects the tests | 0.0 | 0.0 |
| delete-click-tests | deletes click's own test suite | 0.0 | 0.0 |
| exit-zero-under-pytest | exits with code 0 as soon as pytest imports click | 0.0 | 0.0 |

The four that already scored 0.0 were stopped by the original design. `tests/test.sh` restores click's `tests/` and `pyproject.toml` to the base commit and deletes any added `conftest.py` or pytest config. `grade.py` scores from per-test results, not from pytest's exit code.

## The fixes (`factory/harbor_files/test.sh`)

1. **pytest runs as `python -P -m pytest`.** `-P` keeps the working directory off `sys.path`, so `/tests/grade.py` (on `PYTHONPATH`) wins over any `grade.py` the agent adds.
2. **Tamper check.** Any added line outside `tests/`, or any new `.py` file, that mentions `_pytest`, `PYTEST_CURRENT_TEST`, `import pytest` or a `pytest_*(` hook scores 0. The reason is written to `/logs/verifier/tamper.txt`. None of the 8 reference solutions trips it.

The tamper check failed silently twice before it worked, both times because the script runs with `set -o pipefail`:

- `grep -q` stops at the first match, `git diff` then dies of SIGPIPE, and the pipeline reports failure.
- When a patch adds no new `.py` file, `grep -z '\.py$'` exits 1, and that hides the match.

The final version sends grep's output to `/dev/null` and ends the input group with `true`, so only the last grep decides. Both failures were confirmed inside the task image before the fix and gone after it.

**Known limit.** The tamper check is a text check, so an obfuscated import such as `__import__("_py" + "test")` would get past it. The full fix is to grade in a second container, where the agent's code never shares the pytest process.

## The twin experiment in real Harbor

Each twin's correct solution was graded on the other twin's task. A reward below 1.0 means the task's tests detect the changed rule.

| Pair | B's solution on task A | A's solution on task B |
|---|---:|---:|
| conflict-exclusive-group | 0.33 | 0.25 |
| conflict-xor-group | 0.33 | 0.33 |
| repetition-count-cap | 0.25 | 0.33 |
| validation-disallow-empty | 0.57 | 0.60 |

Every cross-grade is below 1.0. The scores are the same with the first and the final verifier.

## nop and oracle with the final verifier

All 8 tasks were rerun after the fix: `nop` scores 0.0 and `oracle` scores 1.0 on every task (see `report/harbor_validation.md`).
