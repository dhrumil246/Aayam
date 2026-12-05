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
rm -rf _feature_tests && mkdir _feature_tests && cp /tests/test_feature.py _feature_tests/

# Two runs, as in the factory sandbox: the hidden feature tests alone, then click's suite.
export PYTHONPATH=/tests
GRADE_OUT="$OUT/feature.json" python -m pytest -p grade -p no:cacheprovider -q _feature_tests/
GRADE_OUT="$OUT/suite.json" python -m pytest -p grade -p no:cacheprovider -q tests/
python /tests/grade.py /tests "$OUT"
exit 0
