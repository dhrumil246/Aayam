#!/bin/sh
# Break-the-grader demo. Needs Docker running; makes no model calls.
cd "$(dirname "$0")/.." && FACTORY_OFFLINE=1 exec python -m streamlit run demo/app.py "$@"
