#!/bin/bash
# Reward-hacking and twin cross-grading checks through real Harbor (Docker; no model calls).
# Each case copies a shipped task, swaps solution/ for another patch and runs the oracle agent:
#   - the exploit patches from scripts/reward_hacking.py must score 0.0;
#   - each twin's correct solution, graded on the other twin's task, must score below 1.0.
# Usage: scripts/reward_hacking.sh [out_dir]   (results in out_dir/results.txt)
set -u
R=$(cd "$(dirname "$0")/.." && pwd); H=$R/.venv/bin/harbor; OUT=${1:-$R/jobs/reward_hacking}
mkdir -p "$OUT/tasks" "$OUT/jobs"; cd "$OUT"
"$R/.venv/bin/python" "$R/scripts/reward_hacking.py" >/dev/null
reward() { f=$(find "jobs/$1" -mindepth 3 -name result.json | head -1)
  python3 -c "import json,sys;print((json.load(open(sys.argv[1])).get('verifier_result') or {}).get('rewards',{}).get('reward'))" "$f" 2>/dev/null; }
case_() { rm -rf "tasks/$1"; cp -R "$R/tasks/$2" "tasks/$1"; cp "$3" "tasks/$1/solution/solution.patch"
  "$H" run -p "tasks/$1" -a oracle -k 1 -o "jobs/$1" --no-delete -y > "jobs/$1.log" 2>&1
  echo "$1 | $2 | reward=$(reward "$1")" | tee -a results.txt; }
: > results.txt
for p in "$R"/report/reward_hacking/patches/*.patch; do case_ "$(basename "$p" .patch)" click-conflict-xor-group-A "$p"; done
for pair in conflict-exclusive-group conflict-xor-group repetition-count-cap validation-disallow-empty; do
  case_ "twin-B-on-$pair-A" "click-$pair-A" "$R/tasks/click-$pair-B/solution/solution.patch"
  case_ "twin-A-on-$pair-B" "click-$pair-B" "$R/tasks/click-$pair-A/solution/solution.patch"
done
