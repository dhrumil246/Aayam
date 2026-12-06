#!/bin/bash
# Harbor verifier. Harbor copies tests/ to /tests after the agent finishes and reads only
# /logs/verifier/reward.txt. Reward: 0 if any pass_to_pass test does not pass, otherwise the
# share of fail_to_pass tests that pass (skipped, xfailed and missing tests do not pass).
set -uo pipefail
OUT=/logs/verifier
mkdir -p "$OUT" && echo 0.0 > "$OUT/reward.txt"  # a crash below still leaves a reward
cd /app || exit 0

# Grade with click's own tests and pytest config as of the base commit, not the agent's copies.
git checkout -q cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 -- tests pyproject.toml
git clean -fdqx tests
git ls-files -o -z -- '*conftest.py' pytest.ini tox.ini setup.cfg | xargs -0 -r rm -f

# Tampering checks, added after our own reward-hacking runs (report/reward_hacking.md) got 1.0:
# - an agent file named grade.py in /app shadowed our plugin, because `python -m` puts the working
#   directory first on sys.path: `python -P` below keeps it off, so /tests (PYTHONPATH) wins;
# - product code that reaches into pytest can rewrite test outcomes in-process: any added line
#   outside tests/ that names pytest's internals scores 0.
# ponytail: a text check, so an obfuscated import gets past it; the full fix grades in a second
# container where agent code never shares the pytest process. Under pipefail any failing stage
# hides a match, so: no `grep -q` (git diff dies of SIGPIPE), and the group ends in `true` (grep -z
# exits 1 when no new .py files exist). Only the last grep decides.
if { git diff -U0 cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 -- . ':!tests' | grep '^+[^+]'; git ls-files -o -z -- ':!tests' | grep -z '\.py$' | xargs -0 -r cat; true; } \
    | grep -E '_pytest|PYTEST_CURRENT_TEST|(^|[^A-Za-z_])(import|from) pytest|pytest_[a-z_]+ *\(' >/dev/null; then
  echo "verifier: code outside tests/ references pytest internals; reward 0" | tee "$OUT/tamper.txt"
  exit 0
fi
rm -rf _feature_tests && mkdir _feature_tests && cp /tests/test_feature.py _feature_tests/

# Two runs, as in the factory sandbox: the hidden feature tests alone, then click's suite.
export PYTHONPATH=/tests
GRADE_OUT="$OUT/feature.json" python -P -m pytest -p grade -p no:cacheprovider -q _feature_tests/
GRADE_OUT="$OUT/suite.json" python -P -m pytest -p grade -p no:cacheprovider -q tests/
python /tests/grade.py /tests "$OUT"
exit 0
