# Clean-clone check

A fresh `git clone` of `main` from GitHub, set up exactly as the README says, with every `FACTORY_*` variable and API key unset and `FACTORY_OFFLINE=1`. Script: `scripts/clean_clone_check.sh`. Run on 6 Dec 2026, macOS with Docker, at commit `8d4c7a4`. The whole run took 15.5 minutes.

| Step | Result |
|---|---|
| Clone and setup (`uv venv`, `uv pip install -e '.[dev,demo]' 'harbor==0.25.*'`) | Harbor 0.25.0 installed |
| Fast tests | 326 passed, 39 deselected (Docker and live-model tests) |
| `python -m factory replay` on all 8 packages, no model calls | 8 of 8 match their recorded evidence |
| `python -m factory.harbor packages/*` compared with the committed `tasks/` | Byte-identical |
| `harbor run -a nop` on all 8 tasks | 8 of 8 scored 0.0 |
| `harbor run -a oracle` on all 8 tasks | 8 of 8 scored 1.0 |

No manual step and no model call was needed. Generating new pairs does need model keys; their cost and manual interventions are in `report/index.html` and decision D-6.

**Note:** this run used the verifier as it was before the tampering fix of the same day (see `report/reward_hacking.md`). nop and oracle were then rerun on all 8 tasks with the hardened verifier; the results are in `report/harbor_validation.md`.
