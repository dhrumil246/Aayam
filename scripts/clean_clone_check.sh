#!/bin/bash
# Clean-clone check: a fresh clone of main, the README's setup, no API keys, every step logged.
set -u
W="${1:-$(mktemp -d)}"; cd "$W" || exit 1
for v in $(env | grep -o '^FACTORY_[A-Z_]*\|^[A-Z_]*API_KEY'); do unset "$v"; done
export FACTORY_OFFLINE=1
step() { echo; echo "=== $(date -u +%H:%M:%S) $*"; }
step "clone"; rm -rf repo; git clone -q https://github.com/dhrumil246/Aayam repo && cd repo && git log --oneline -1
step "setup (README)"; uv venv -q -p 3.12 .venv && uv pip install -q -p .venv -e '.[dev,demo]' 'harbor==0.25.*' && .venv/bin/harbor --version
step "fast tests"; .venv/bin/python -m pytest -q 2>&1 | tail -1
step "offline replay of every package"
for p in packages/*/; do printf "%s " "$p"; .venv/bin/python -m factory replay "$p" | python3 -c "import json,sys;print('matches' if json.load(sys.stdin).get('matches') else 'DIFFERS')"; done
step "rebuild Harbor tasks from packages and compare with committed tasks/"
.venv/bin/python -m factory.harbor packages/* --out /tmp/cc-tasks >/dev/null && diff -rq /tmp/cc-tasks tasks && echo "tasks/: identical"
step "harbor nop and oracle on every task"
for t in tasks/*/; do n=$(basename "$t"); for a in nop oracle; do
  .venv/bin/harbor run -p "$t" -a $a -k 1 -o "jobs/$a-$n" --no-delete -y >"jobs-$a-$n.log" 2>&1
  f=$(find "jobs/$a-$n" -mindepth 3 -name result.json | head -1)
  r=$(python3 -c "import json,sys;print((json.load(open(sys.argv[1])).get('verifier_result') or {}).get('rewards',{}).get('reward'))" "$f")
  echo "$n $a reward=$r"
done; done
step "done"
