#!/bin/bash
# Oracle: apply the reference patch the factory validated (Harbor mounts solution/ at /solution).
set -euo pipefail
cd /app
git apply /solution/solution.patch
