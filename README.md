# Aayam: Twin-Ticket Task Factory

We turn `pallets/click` into new, runnable feature tasks. Tasks come in **twins**: two standalone tickets that differ in one rule. The factory finds the exact case a grader must check to tell them apart, and proves its tests reject plausible wrong implementations.

A blind solver missed the changed rule in 4 of 8 tickets, and each miss failed exactly that rule's tests ([report/twin_solver_matrix.md](report/twin_solver_matrix.md)). A task every model solves can't tell good agents from bad ones; ours catch a real failure: not reading the ticket.

## Quickstart for reviewers

Needs Python 3.12, git and Docker (running). None of these steps needs an API key. Times are on a laptop; the first Docker build takes about 2 minutes.

```bash
git clone https://github.com/dhrumil246/Aayam && cd Aayam
uv venv -p 3.12 .venv && uv pip install -p .venv -e '.[dev,demo]' 'harbor==0.25.*'
```

1. **Fast tests** (seconds, no Docker):
   ```bash
   .venv/bin/python -m pytest
   ```
2. **Harbor validation** of every task, using the official nop and oracle commands. Expect `nop` = 0.0 and `oracle` = 1.0, about 3 minutes per run. Our results are in [report/harbor_validation.md](report/harbor_validation.md).
   ```bash
   for t in tasks/*/; do
     .venv/bin/harbor run -p "$t" -a nop    -k 1 -o jobs/nop    --no-delete -y
     .venv/bin/harbor run -p "$t" -a oracle -k 1 -o jobs/oracle --no-delete -y
   done
   ```
3. **Offline replay** of each task's full evidence: tests, mutants, held-out patches and probe. It makes no model calls, and every package should print `"matches": true`.
   ```bash
   for p in packages/*/; do FACTORY_OFFLINE=1 .venv/bin/python -m factory replay "$p"; done
   ```
4. **The app:** the Factory page walks any saved run through Request, Tickets, Generate, Evidence and Ship; the story, "try it", full demo and report are under **More**.
   ```bash
   .venv/bin/python -m factory ui      # then open http://localhost:8501
   ```
5. **Generate a new pair** (needs model keys: `cp .env.example .env`, then fill it in; see "Models and tools used"):
   ```bash
   .venv/bin/python -m factory generate --family validation      # prints accepted or the gate that rejected it
   .venv/bin/python -m factory export <pair_id>                   # packages/click-<pair_id>-A|B
   .venv/bin/python -m factory.harbor packages/click-<pair_id>-A packages/click-<pair_id>-B   # tasks/
   ```

On Windows, use `.venv\Scripts\python` and `.venv\Scripts\harbor`, and run the loops in Git Bash or WSL.

**What's where**

| Path | What it is |
|---|---|
| [tasks/](tasks/) | The deliverable: 8 tasks (4 twin pairs) in Harbor 0.25 format: `instruction.md`, `task.toml` (40-char `base_commit`), `environment/`, `solution/`, `tests/` with `fail_to_pass.json` and `pass_to_pass.json` |
| [packages/](packages/) | The same tasks with their full evidence bundle (mutants, held-out patches, logs), for offline replay |
| [report/](report/) | Harbor validation, replay checks and the evidence report |
| [docs/technical.md](docs/technical.md) | Technical explanation: design decisions, assumptions, models, variation strategy, validation evidence, manual interventions |
| [factory/](factory/) | The pipeline ([pipeline.py](factory/pipeline.py) runs every stage) |

## Setup

Needs Python 3.12, git, and Docker Desktop (running).

```bash
uv venv -p 3.12 .venv && uv pip install -p .venv -e '.[dev,demo]'
```

or, without uv: `python3.12 -m venv .venv && .venv/bin/pip install -e '.[dev,demo]'`.

Model settings: `cp .env.example .env` and fill in your key. `.env` is gitignored, and shell variables win over it. It isn't read under pytest, so export the variables in your shell for `pytest -m llm`.

```bash
.venv/bin/python -m pytest              # fast tests: no Docker, no API key
.venv/bin/python -m pytest -m docker    # sandbox tests; first run builds the pinned image (~2 min)
.venv/bin/python -m pytest -m llm       # real model calls (needs FACTORY_API_KEY)
```

### Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `FACTORY_API_KEY` | unset | Model provider key. Never commit it. |
| `FACTORY_PROVIDER` | `anthropic` | `anthropic`, `groq`, or `openai-compatible` (any OpenAI-style chat API: Gemini, OpenRouter, Ollama, ...) |
| `FACTORY_BASE_URL` | unset | API base URL. Required for `openai-compatible`; overrides Groq's preset URL |
| `FACTORY_MODEL_DEFAULT` | `claude-opus-5-5` | Model when a stage doesn't name one. Set it to a provider model id when not using Anthropic |
| `FACTORY_ROLES_GROQ` | unset | Comma-separated roles (e.g. `expect,classify,judge`) sent to Groq instead of the default provider. A call that names its own model is never routed |
| `FACTORY_GROQ_API_KEY` | unset | Groq key for the routed roles |
| `FACTORY_GROQ_MODEL` | `openai/gpt-oss-120b` | Groq model for the routed roles |
| `FACTORY_ROLES_OPENROUTER`, `FACTORY_OPENROUTER_API_KEY`, `FACTORY_OPENROUTER_MODEL` | unset, unset, `anthropic/claude-haiku-5.5` | The same routing to OpenRouter (paid). `.env.example` sends only `reference,repair_reference` there; see the credits note below |
| `FACTORY_OFFLINE` | unset | `1` = serve model calls from the cache only; never contact a provider |
| `FACTORY_PAIR_BUDGET_USD` | `5` (`.env.example`: `0.20`) | Spending cap per pair, summed over all its runs. Gemini Flash Lite is missing from `llm.PRICES` and costs $0; Groq calls are priced but tiny, so in practice the cap counts paid calls |
| `FACTORY_RUNS` | `runs` | Where run state, caches and logs go |

### Shared OpenRouter credits ($2 for the whole team, until submission)
Only `reference` and `repair_reference` are paid; every other role stays on free Gemini and Groq.
- One paid call costs about $0.005 (43K tokens in). A pair run makes 2–10 of them, so about $0.01–0.05. The $2 covers roughly 40–150 pair runs for all of us together.
- Don't add roles to `FACTORY_ROLES_OPENROUTER` or change `FACTORY_OPENROUTER_MODEL` without agreeing it in `outbox/decisions.md`. Sonnet would cost 20 times as much.
- Test one pair with `--pair-id`, not a batch with `--n`. Fix a bug, then resume with `--pair-id X --reopen`: cached replies are free. `--reopen` only re-opens pairs a stage error rejected; a gate's rejection is final.
- Keep `FACTORY_PAIR_BUDGET_USD=0.20`, so a pair that keeps retrying stops itself.
- If you don't need a paid call (prompt work, gate tests), leave `FACTORY_ROLES_OPENROUTER` empty or use `FACTORY_OFFLINE=1`.
- Your own spend: `python3 -c "import json; print(sum(json.loads(l)['usd'] for l in open('runs/costs.jsonl') if '\"anthropic/' in l))"`. The OpenRouter dashboard shows the team total.
- The key is shared privately; never put it in the outbox, a commit or a log.

## Commands

**Run the app first:** `python -m factory ui` opens http://localhost:8501 on the Factory page: every saved run in the left rail, and five steps (Request, Tickets, Generate, Evidence, Ship) that follow one pair from the feature request to its Harbor tasks. The story, a guided "try it", the full demo and the evidence report sit under **More**. Add `--live` (with keys in `.env`) to start real runs from the New feature screen. It needs `.[demo]` installed (`uv pip install -p .venv -e '.[demo]'`) and Docker for the live parts, and it makes no model calls. The older entry points below still work on their own.

```bash
.venv/bin/python -m factory ui [--live]                                         # the app (offline unless --live)
.venv/bin/python -m factory generate --family conflict [--n 3] [--pair-id ID]   # generate + validate twin pairs (resumable)
.venv/bin/python -m factory evaluate PAIR_ID --models claude-sonnet-5-5,claude-opus-5-5   # blind solver + diagnosis
.venv/bin/python -m factory export --all [--out packages]                      # write task packages for accepted pairs
.venv/bin/python -m factory report [--out report/index.html]                   # static evidence report
.venv/bin/python -m factory replay packages/<package>                          # re-run all evidence, zero model calls
```

Families: `conflict`, `precedence`, `repetition`, `validation`, `lifecycle`, `deprecation`, `retry`.

## Architecture

```
 pin click 8.5.1 ─▶ surface map ─▶ seed + policy pair ─▶ G8 novelty ─▶ G9 realism
                                                                   │
     contracts A/B ─▶ tickets A/B ─▶ held-out patches (ticket only) ─▶ reference patches A/B
                                                                   │
     ticket-derived expectations ─▶ graders A/B (+ initial snapshot)
                                                                   │
     gauntlet: G1 fail-before · G2 pass-after · G3 stability · G4 public API
               G5 pivot probe + cross-grade · G6 mutants · G7 traceability
               ── failure ─▶ repair (max 2) ─▶ else reject with reason
                                                                   │
     G6h held-out check (measurement only) ─▶ accepted ─▶ blind solver + diagnosis ─▶ export ─▶ report
```

- **Patched code only runs in Docker:** `python:3.12-slim` pinned by digest, a hash-locked `docker/requirements.lock`, network off ([factory/sandbox.py](factory/sandbox.py), [factory/worker.py](factory/worker.py)).
- **One model door:** [factory/llm.py](factory/llm.py). It caches responses, logs cost, caps spending per pair and has an offline mode.
- **Orchestration:** [factory/pipeline.py](factory/pipeline.py) runs every stage and saves state to `runs/<pair_id>/`, so killed runs resume.
- Technical explanation (design decisions, models, task variation, validation evidence, manual interventions): [docs/technical.md](docs/technical.md). Full design: [docs/design.md](docs/design.md). Decisions: [outbox/decisions.md](outbox/decisions.md).

## Reused open source

click (the target repo), pytest, Hypothesis, Docker, Harbor 0.25.0 (task format and nop/oracle validation), uv (setup and lock generation), Streamlit (demo), three.js 0.170 (project website). Model calls use only the Python standard library (`urllib`); no provider SDK is required.

## Models and tools used

Every model call goes through [factory/llm.py](factory/llm.py) and is logged to `runs/costs.jsonl`. The table below lists every model in the team's logs (Dhrumil's, Heet's and Urja's machines, 28 Nov to 5 Dec 2026). Unpriced free tiers count as $0.

| Model | Provider | Calls | Used for |
|---|---|---:|---|
| `gemini-3.5-flash-lite` | Google Gemini (OpenAI-compatible API) | 858 | Default for every role in the final batches: surface, seed, realism, contracts, grader, repair_grader, mutants, held-out and valid-alternative patches, blind solver, diagnosis |
| `anthropic/claude-haiku-5.5` | OpenRouter (paid) | 79 | `reference` and `repair_reference` only (D-5). About $0.60 in total, the team's only paid spend |
| `openai/gpt-oss-120b` | Groq | 166 | Small ticket-only roles: expectations, finding classification, judge, novelty terms and judge, reference file choice (D-4) |
| `deepseekv4.1-flash-1017` | Sarvam AI | 73 | Earlier default (28 Nov to 5 Dec) and the sensitivity experiment |
| `sarvam-105b` | Sarvam AI | 35 | Held-out and valid-alternative patches in earlier runs |
| `gemini-3-flash-preview`, `gemini-flash-latest`, `qwen/qwen3.8-27b` | Google Gemini, Groq | 25 | One-day trials (28 Nov), not used for accepted pairs |

`claude-opus-5-5` is the code's fallback default (`FACTORY_MODEL_DEFAULT`), but no call to it was ever recorded. We also tried NVIDIA NIM (MiniMax M3.1 Flash) and Antigravity, and dropped both before any pair used them (D-5).

**Coding agents used to build the factory:** Claude Code with Claude Opus 5.5 (Dhrumil, Heet and Urja; `Co-Authored-By` trailers in the history). Heet also used its `impeccable` and `web3d` skills for the website. Akshat's tools are being confirmed (see `outbox/`). No one called the Anthropic API directly.

## Limitations

- One repo validated end to end. Carrying over means writing a new `factory/adapter_<repo>.py`.
- The AI judge in diagnosis can be wrong. Showcase verdicts are human-checked; the rest are logged as model judgments.
- Ticket-derived expectations come from a model reading the ticket. They are checked against both references, but a shared misreading is possible.
- Differential search only explores the declared input grammar. Shrunk examples are small, not guaranteed shortest.
- LLM mutants approximate real solver mistakes; they don't cover all of them.
- 24 click pager tests that need the `less` binary are excluded (`adapter_click.ENV_EXCLUDED`).
- The sensitivity experiment covers few models and pairs. It's a demonstration, not a benchmark result.

## License

The factory is MIT-licensed ([LICENSE](LICENSE)). Generated tasks modify `pallets/click`, which is BSD-3-Clause; each task's `task.toml` records that licence.

## Contributing

Who owns which files, and the branch and test rules, are in [AGENTS.md](AGENTS.md). Team decisions are in [outbox/decisions.md](outbox/decisions.md).
