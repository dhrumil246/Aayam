> Written by Heet and Dhrumil, 5–6 Dec 2026. Two facts still waiting on a teammate's answer are marked **[VERIFY]**.

# Aayam: Twin-Ticket Task Factory — Technical Explanation

Innodata AI Hackathon, Track 1 (Coding Task Factory) · target repo `pallets/click` 8.5.1 (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) · draft of 5 Dec 2026

> Every figure comes from files in this repository (`runs/` merged from both generation machines, `packages/`, `tasks/`, `report/`) unless marked otherwise.

## 1. What it is

1. A Python 3.12 CLI (`python -m factory`) that turns one pinned repository, `pallets/click`, into new, runnable feature tasks: ticket (Markdown), reference patch, hidden pytest grader, and evidence.
2. Tasks come in **twins**: two standalone tickets that share a feature and differ in exactly one rule (the *pivot*), e.g. "conflicting flags are a usage error" vs "the last flag wins".
3. Every grader must pass a gauntlet: fail-before / pass-after / stability / public-API lint, then twin separation, differential search, LLM mutants with ticket-based equivalence, traceability, and a held-out check with wrong patches written before the reference existed.
4. All patched code runs in Docker (`python:3.12-slim` pinned by digest, hash-locked dependencies, `--network none`).
5. Every exported package can be re-checked **with zero model calls** (`python -m factory replay <package>`), and all 8 exported packages replay with matching results (macOS with every API key unset; the exclusive-group pair also on Windows).

## 2. Pipeline architecture

One orchestrator (`factory/pipeline.py`) runs the stages listed in `pipeline.STAGES`. It saves `runs/<pair_id>/pair.json` and `state.json` after every stage, so a run that is killed picks up where it stopped. A gate failure rejects the pair and the reason is logged. A stage *error* (for example a reply cut off mid-JSON) marks the pair `stage_error`, and only such pairs can be re-opened (`--reopen`).

```
 pin click 8.5.1 (SHA + image digest + hash lock)        factory/pin.json, docker/
        │
 [1] surface map ─▶ [2] seed + policy pair A/B ─▶ G8 novelty ─▶ G9 realism (rubric ≥ 4.0)
        │
 [3] contracts A/B (numbered reqs, one pivot clause, grammar, probe, demo_app) ─▶ validate_contracts
 [4] tickets A/B (Markdown rendered from contracts)
 [5] ticket-only EXPECTATIONS for the probe ──▶ reject if A and B expect the same thing
 [6] HELD-OUT wrong patches + valid alternative per side   (ticket only, BEFORE any reference)
 [7] reference patches A/B   (search/replace edits → difflib diff; apply + click suite + probe)
 [8] graders A/B from contract + ticket + expectations; snapshot test_<side>_initial.py
        │
 [9] gauntlet loop ── G1 fail-before · G2 pass-after (+ full click suite) · G3 5× stability
        │             G4 public-API AST lint · G5 pivot probe + cross-grade
        │             G5s differential search (Hypothesis) · G6 mutants · G7 traceability
        │   fail ─▶ repair grader or reference (max 2 per side) ─▶ else reject with reason
        ▼
 [10] G6h held-out check (measurement only, never feeds a repair) ─▶ ACCEPTED
        │
 [11] blind solver + three-way diagnosis ─▶ [12] export packages ─▶ [13] static report
                                              └─▶ replay (no factory.llm import)
```

| Gate | What it checks | Code |
|---|---|---|
| G0 | click's own suite is green on base (24 pager tests that need `less` are excluded everywhere) | `gates_basic.py`, `adapter_click.ENV_EXCLUDED` |
| G1 | Every `test_new__*` fails on base for an expected reason (assertion or missing public API); every `test_preserved__*` passes | `gates_basic.g1_fail_before` |
| G2 | Reference passes its grader **and** click's full existing suite | `gates_basic.g2_pass_after` |
| G3 | G1/G2 results identical over 5 runs | `gates_basic.g3_stability` |
| G4 | Grader uses no private names (AST scan) | `gates_basic.g4_public_api` |
| G5 | Each reference meets its own ticket's pivot assertions and breaks its twin's; cross-grade fails on the pivot with an assertion | `validate/probe.py` |
| G5s | Differential search between the two references; must find a pivot difference; a shared-clause difference sends both references to repair | `validate/search.py` |
| G6 | One LLM mutant per requirement; each must be killed, or shown equivalent (no distinguishing input, or meets every ticket-derived assertion on that input) | `validate/mutants.py`, `validate/equivalence.py` |
| G7 | Every requirement has ≥1 test and ≥1 killed (or logged-equivalent) mutant | `validate/trace.py` |
| G6h | Held-out wrong patches vs **initial** and **final** grader; the valid alternative must pass the final grader | `evaluate/heldout.py` |
| G8 / G9 | Novelty (grep of click source/docs/CHANGES + model judge) / realism rubric (threshold 4.0) | `propose/novelty.py`, `propose/realism.py` |

## 3. Design decisions and why

**Twin tickets.** A single LLM-written ticket plus tests can "pass" validation while testing nothing that matters. Twins force the factory to show, by running code, that the grader separates two plausible readings. Cross-grading is a free negative control: the twin's reference is a realistic wrong implementation for the other ticket. (Design §1, §8.)

**Expected outcomes come from the ticket, never from a reference.** For the pivot probe, a separate model call (`validate/expect.py`, prompt `prompts/validate/expect.md`) sees only one ticket, the probe input and the demo app (itself written from the ticket). It returns semantic assertions (`exit_code == 2`, "both flags named"), checked against an allow-list. It never returns full output strings. So wording the ticket leaves open is never asserted, and a reference's own bug can't become the expected answer. Expectations are derived *before* any paid reference call. If A's and B's expectations are identical, the pair is rejected at once, because its probe can't tell the twins apart.

**Held-out patches written before the references.** `make_heldout` / `valid_alternative` see only the ticket and the base repo, and run before stage [7]. A team rule (AGENTS.md Rule 2) applied the same independence to people: the held-out author never opened references or graders first. Held-out patches never feed a repair, so G6h measures the grader instead of training it.

**Differential search as a lead finder, not an oracle.** Hypothesis draws invocations from the contract's grammar (200 examples per pass by default) and sends each to two persistent worker containers. Disagreements are shrunk and re-confirmed in fresh containers. Search compares exit code and exception type first, and output text only after that. Without this order, a wording difference the ticket allows had hidden a real order bug (M1, `docs/m1.md`). Each finding is then labelled pivot / shared / open: pivot findings become candidate tests, shared findings mean a reference is wrong, and open findings are ignored and logged.

**Mutation testing plus ticket-equivalence (G6).** Two LLM references can share a bug, and cross-grading would stay green. So every requirement gets a targeted "plausible wrong" mutant, written as search/replace edits against the original source. `make_mutants` retries a mutant (up to 3 tries) if it doesn't apply, doesn't load, or behaves exactly like the reference. This was added after cheap models produced mostly no-op mutants: on the golden pair kills went from 0/4 + 1/4 to 4/4 + 4/4. A survivor is excused only if search finds no distinguishing input within the grammar, or if on the distinguishing input it meets every ticket-derived assertion (checked fact, not a model label). Excused mutants are listed openly in the report.

**G6h held-out check.** The headline number is how many independent wrong patches the *initial* grader accepts versus the *final* one. Two refinements, both added on 5 Dec, keep a bad model-written patch from distorting it. A "wrong" patch that the final grader accepts and a ticket-only judge calls correct is `heldout_actually_valid` and isn't counted. A "valid alternative" that the final grader rejects and the judge says the ticket forbids is `valid_alt_actually_wrong` and counts as no evidence. A valid alternative that doesn't apply also counts as no evidence. The gate still fails when the final grader rejects a usable correct alternative, or when there is no alternative at all.

**Blind solver and three-way diagnosis.** A separate model gets only the ticket and the base repo. If its patch fails, search finds the smallest disagreeing input against the reference. A judge that sees only the ticket and that input then decides: *solver mistake* (ticket determines the output), *grader mistake* (ticket allows it: fix the test), or *ambiguous ticket* (add a clause or accept both). A patch that doesn't build is `solver_failed_to_build` and is kept out of the counts.

**Requirement-sensitivity experiment.** Both twin tickets go to the same model in separate blind runs, and both patches run on the pivot probe. We report only what we observed (shared-clause pass rate, pivot pass rate, "same outcome on the distinguishing case"), not why the model behaved that way.

**Model-free offline replay.** `export.replay` re-runs matrix, probe, mutant, held-out and solver evidence from saved files only and compares with `evidence/*.json`. It never imports `factory.llm` (enforced by `test_replay_never_imports_llm`), so a missing cache entry can never turn a replay into a model call. The Streamlit demo calls the same function. `FACTORY_OFFLINE=1` separately lets the generation pipeline run from the response cache.

**Docker sandbox, network off, pinned digest.** All patched click code runs in `docker run --network none` (`factory/sandbox.py`, `factory/worker.py`). The image is `python:3.12-slim@sha256:191083cd…51b4b`, and the image's pip installs use `--require-hashes` from `docker/requirements.lock` (pytest, hypothesis, flit_core). click itself is a git checkout at the pinned SHA. Subprocess output is decoded as UTF-8 on every platform (a Windows cp1252 crash was found and fixed on 5 Dec).

**Model writes edits, code writes diffs.** References, mutants, held-out patches and solver patches are requested as `{"edits":[{"path","old","new"}]}` against source shown in the prompt, and turned into a unified diff by `difflib` (`evaluate/solver.to_diff`). Cheaper models corrupted hand-written hunk headers (3/3 failures on the first real run).

**One model door.** All calls go through `factory/llm.py`. It handles provider choice, per-role routing, a SHA-256 response cache keyed on model and prompt, a cost log (`runs/costs.jsonl`), a per-pair budget cap (`FACTORY_PAIR_BUDGET_USD`), retries on 429/503 and dropped connections, and offline mode. No other module imports a provider SDK.

**Repo specifics isolated.** Everything click-specific (pin, image, test command, excluded tests, worker harness) lives in `factory/adapter_click.py` and `docker/`. Moving to another repo means writing a new adapter. We have not done that.

## 4. Core assumptions

- The pinned click release (8.5.1) and its test suite are the ground truth for "existing behaviour". 24 pager tests that need the `less` binary are excluded identically on base, reference and every patch.
- A feature is only gradable through the **public** click API, exercised by `CliRunner` on a demo app that is identical for A and B. Graders may not touch private names (G4).
- A ticket's requirements are the full spec. Anything listed under "Left to you" (wording, punctuation, exit code where unstated) is never asserted.
- A model reading only the ticket can state what the ticket requires on a specific input. This is checked against both references, but a misreading shared by the expectation model and the reference model is possible.
- The contract's input grammar covers the inputs that matter. Search explores nothing outside it, and shrunk cases are small, not provably minimal.
- LLM mutants and LLM held-out patches stand in for real solver mistakes. They cover some of them, not all.
- Docker Desktop on Windows and Docker on macOS behave the same. This held after the UTF-8 and `git init` fixes, and replay matched on both.

## 5. Reused components

| Component | Version / pin | Used for |
|---|---|---|
| `pallets/click` | 8.5.1 @ `cf19179e` | Target repository |
| Python | 3.12 | Factory and sandbox |
| pytest | hash-locked in `docker/requirements.lock`; `pytest>=8` (dev) | Graders, click's suite, our 263 fast + 39 Docker/LLM tests |
| Hypothesis | `hypothesis>=6.100` | Invocation generation and shrinking in differential search |
| flit_core | hash-locked | Building click inside the image |
| Docker | `python:3.12-slim@sha256:191083cd…` | Sandbox (network off) |
| Streamlit | `streamlit>=1.35` (extra `demo`) | Break-the-grader demo (`demo/app.py`) |
| three.js | 0.170.0 via jsDelivr | Project website `demo/web/index.html` only |
| Anthropic Python SDK | `anthropic>=0.40` (extra `llm`) | Anthropic provider path in `llm.py` (see §6) |
| Python stdlib `urllib`, `difflib`, `ast`, `argparse` | — | OpenAI-compatible HTTP client, diff building, G4 lint, CLI |
| GitHub Actions | `.github/workflows/ci.yml` | Key-free `pytest` on every PR + Docker `twin-replay` of the golden pair |
| uv, git, `gh` (optional) | — | Environment setup, checkouts, novelty search |
| mutmut | `mutmut>=3` (extra `mutation`) | Declared as an optional bonus; **not called anywhere in `factory/`**. All mutation evidence comes from LLM mutants |
| Harbor | 0.25.0 | Required task format and judge harness. `python -m factory.harbor` writes `tasks/` from `packages/`; every task validated with `nop` and `oracle` (`report/harbor_validation.md`) |

## 6. Model choices

### 6.1 Models in the pipeline

These are the distinct `model` values in the two machines' `runs/costs.jsonl` logs, which together hold every generation run: Heet's (472 calls), Dhrumil's (717 calls) and Urja's (47 calls: golden-pair tests and M1), 28 Nov to 5 Dec. Calls are the logs summed. Akshat's log is being collected (asked in `outbox/`, 5 Dec).

| Model | Provider (API) | Calls | Roles | Why | Cost |
|---|---|---|---|---|---|
| `gemini-3.5-flash-lite` | Google Gemini, OpenAI-compatible endpoint | 858 (Heet 303, Dhrumil 523, Urja 32) | default for every role in the 5 Dec batches: surface, seed, novelty, realism, contracts, expect, grader, repair_grader, mutant, classify, heldout, valid_alt, reference_files, blind solver, diagnosis judge | Free tier with large input limits (250K tokens/min) that fits prompts containing click source (D-4) | $0 (free tier) |
| `anthropic/claude-haiku-5.5` | OpenRouter (paid) | 79 (Heet 25, Dhrumil 54) | `reference` and `repair_reference` only | Flash Lite wrote no-op references or couldn't fix its own bugs across 8 runs; Haiku costs about $0.005–0.0075 per reference call (D-5) | **$0.60** ($0.22 + $0.38), the team's only paid spend; shared cap $2 |
| `deepseekv4.1-flash-1017` | Sarvam AI, OpenAI-compatible | 73 | default model 28 Nov–5 Dec on several runs: seed, novelty, realism (incl. re-scoring after the prompt fix), contracts, reference (6), grader, mutant, expect, solver and judge; sensitivity experiment model | Cost; used after Anthropic was dropped (D-3) | $0 (unpriced) |
| `sarvam-105b` | Sarvam AI | 35 | `heldout` (26), `valid_alt` (9) via `FACTORY_MODEL_HELDOUT` | A held-out author different from the reference model | $0 (unpriced) |
| `openai/gpt-oss-120b` | Groq | 166 (Heet 11, Dhrumil 140, Urja 15) | first real `generate` run (28 Nov): surface, seed, novelty, realism, contracts. D-4 routes `expect, classify, judge, novelty_terms, novelty_judge, reference_files` to it. M1's `expect` calls (2, about $0.001) | Fast free tier for small ticket-only prompts; a different model from the reference writer lowers the risk of a shared misreading (D-4) | $0 (free tier) |
| `gemini-3-flash-preview` | Google Gemini | 21 | 28 Nov trials: heldout (14), valid_alt (4), reference (2), reference_files (1) | Trial of a stronger Gemini for patch writing | $0 |
| `gemini-flash-latest` | Google Gemini | 2 | heldout (28 Nov trial) | Trial | $0 |
| `qwen/qwen3.8-27b` | Groq | 2 | heldout (28 Nov trial) | Trial | $0 |
| `claude-opus-5-5` | Anthropic API | **0 recorded** | code default (`llm.DEFAULT_MODEL`) and default in early messages; dropped as too costly (D-3, 28 Nov) | Original default | none in any log; Urja confirmed she never called it; Akshat is confirming |
| `claude-sonnet-5-5`, `claude-haiku-5-5` | Anthropic API | 0 recorded | price table and the README example for `evaluate --models` only | — | not used |

Evaluated and **not** used: NVIDIA NIM MiniMax M3.1 Flash (stalled on 43K-token prompts), and Antigravity (only supports Gemini's Interactions API) (D-5).

Notes: models missing from `llm.PRICES` are costed at $0 by design (free tiers), so reported cost counts paid calls only and isn't a list-price estimate. Model ids are part of the cache key, so `FACTORY_OFFLINE=1` re-generation needs the same routing; package replay doesn't. Gemini's free tier may use prompts to improve Google products (noted in D-4).

### 6.2 Coding agents and tools used to build the project

| Tool | Evidence | Who |
|---|---|---|
| **Claude Code** (Anthropic), model **Claude Opus 5.5** | `Co-Authored-By: Claude Opus 5.5` on 72 of 120 commits (Heet 39, Dhrumil 33); per-person plans in `docs/agents/*.md` are written for agentic workers using the `superpowers` subagent-driven-development / executing-plans skills; this document was drafted with Claude Code | Heet, Dhrumil |
| Claude Code skills `impeccable` (UI design) and `web3d` (three.js, from `Heet-P/skills`, `skills-lock.json`) | Untracked `.claude/skills`, `.agents/skills`, `skills-lock.json` on Heet's machine (5 Dec) | Heet, project website |
| OpenAI Codex, GitHub Copilot | Only config the `impeccable` skill installer wrote (`.codex/hooks.json`, `.github/agents/impeccable-*.agent.md`, `.github/hooks/`); no commit evidence | [VERIFY: were they used?] |
| Claude Code (Claude Opus 5.5), no other agent | Urja's reply, M-20261205-urja-1 | Urja |
| Unknown | Akshat's commits carry no agent trailer | [VERIFY: Akshat's coding agents/models] |

## 7. Task variation strategy

**Behaviour families.** Seeds are drawn per family: `conflict`, `precedence`, `repetition`, `validation`, `lifecycle`, `deprecation`, `retry` (design §9). Each family names a different kind of rule: how options clash, which value source wins, what repetition does, error collection, ordering, deprecation, re-prompting. A seed is tied to a real click extension point from the surface map. It must pass G8 novelty against click's source, docs and CHANGES (one deprecation seed was rejected because click already has `deprecated=`), and G9 realism, which requires a stakeholder reason for each policy.

**Twin rule pairs.** Within a pair, one numbered requirement (the pivot) differs. Everything else, including the demo app and the public API, is identical. Variation between twins is therefore behavioural and *proven by execution*: G5 shows each reference meets its own pivot assertions and fails its twin's, and the cross-grade fails the twin on a `test_new__<pivot>__…` test with an assertion. Rewording can't pass this gate.

**Accepted tasks (4 pairs, 8 tasks):**

| Pair | Family | Feature | Pivot A | Pivot B | Probe |
|---|---|---|---|---|---|
| `conflict-exclusive-group` | conflict | `click.Option(exclusive=[...])` | usage error naming all competing flags (exit 2) | keep the first flag, drop later ones, warn (exit 0) | `--foo --bar` |
| `conflict-xor-group` | conflict | `click.Option(xor_group="…")` | usage error listing conflicting options | rightmost option wins silently | `--foo --bar` |
| `repetition-count-cap` | repetition | `click.Option(max_count=N)` | usage error when exceeded | silently cap at N | `-v -v -v` |
| `validation-disallow-empty` | validation | `click.Option/Argument(disallow_empty=True)` | whitespace-only values are rejected too | whitespace-only values are valid; only `""` is rejected | `--name '   '` |

**Distinctness.** The 8 tasks are standalone and separately graded, and the A and B tasks in each pair require different observable behaviour, which G5 proves by execution. Counted strictly, `conflict-exclusive-group` A and `conflict-xor-group` A ask for the same rule (error on mutually exclusive options), so we count **7 substantively different tasks**, above the minimum of 5. Counting a twin pair as one feature (design §19), we have **4 features in 3 families** (conflict, repetition, validation), short of our own target of 8–12 pairs across at least 5 families. 54 pairs were attempted across all 7 families; the funnel (§8) shows why the rest were rejected. Precedence and retry seeds keep failing realism (G9): the judge finds those features don't fit click.

## 8. Validation evidence

All figures below come from files in the repo unless marked otherwise.

**Basic matrix (Harbor's nop = 0.0 / oracle = 1.0 equivalent).** For all 8 packages, `evaluator/evidence/matrix.json` records G1 (every `test_new__*` fails on base with `missing_api` or an assertion; every `test_preserved__*` passes), G2 (reference passes its grader and click's full suite; `existing_suite_failed: []`), G3 (5 identical runs) and G4 (no private names). All pass (`packages/*/evaluator/meta.json`, `gates`). Harbor itself agrees: `harbor run -a nop` gives **0.0** and `-a oracle` gives **1.0** on all 8 tasks in `tasks/` (Harbor 0.25.0, 5 Dec; `report/harbor_validation.md`). For the first 6 tasks we also put each of the 37 recorded mutant, held-out and solver patches in `solution/` and ran Harbor's verifier. It agrees with the factory's grading on 36. Equivalent mutants and accepted valid alternatives score 1.0, and every wrong patch scores below 1.0. The 37th, count-cap-A `wrong_2`, passes the feature tests but breaks 6 of click's `test_info_dict` tests: G6h grades held-out patches with feature tests only, while Harbor's reward also runs the regression suite and scores it 0.0.

**Twin separation (G5).** All 4 pairs pass. Example (`conflict-exclusive-group`, `--foo --bar`): ref A exits 2 with `Error: The options '--foo', '--bar' are mutually exclusive.`, ref B exits 0 with `Warning: '--bar' is ignored…`. Cross-grading fails each reference on the twin's pivot tests, as assertions only.

**Mutation testing (G6/G7), accepted packages.**

| Package | Mutants | Killed | Equivalent (logged, with reason) | Survivors |
|---|---|---|---|---|
| exclusive-group A | 4 | 4 | 0 | 0 |
| exclusive-group B | 4 | 3 | 1 (R3: no distinguishing input in grammar) | 0 |
| xor-group A | 2 | 1 | 1 (R1) | 0 |
| xor-group B | 2 | 2 | 0 | 0 |
| count-cap A | 2 | 2 | 0 | 0 |
| count-cap B | 2 | 2 | 0 | 0 |
| disallow-empty A | 3 | 2 | 1 (R1: no distinguishing input in grammar) | 0 |
| disallow-empty B | 3 | 3 | 0 | 0 |
| **Total** | **22** | **19** | **3** | **0** |

Golden pair: 4/4 killed on both sides after the retry fix, up from 0/4 + 1/4 (outbox M-20261129-urja-4).

**Held-out check (G6h).**
- **Golden pair (headline):** the weak initial grader accepts **3 of 3** held-out wrong patches. The final grader accepts **0 of 3**, and `valid_alt_A` still passes (outbox M-20261205-heet-2; website `DATA.heldout`). The third wrong patch, which ignores conflicts declared by parameter name, was caught only after G6h exposed it and a name-based test was added (M-20261129-urja-3).
- **M1 (`docs/m1.md`):** search found `--yaml --json` (exit 2 vs exit 0) and `--json --yaml` (unnamed options). The ticket-only expectation produced one new test that rejects both wrong patches and still accepts the reference and a valid alternative the repair never saw.
- **Accepted generated pairs:** 19 held-out wrong patches. Two (count-cap A `wrong_2`, disallow-empty A `wrong_1`) were judged `heldout_actually_valid`. Of the other 17, 16 were rejected by **both** the initial and final graders (0 → 0). The last, disallow-empty B `wrong_1`, is accepted by the final grader. Its initial grader rejected it, but that grader also rejected the correct reference (`initial_passes_reference: false`, the reason G2 failed and the grader was repaired), so the rejection wasn't evidence. The final grader misses it for a real reason: the patch checks for empty values before type coercion, R1 says after, and no test uses a coercing type (`docs/m1.md`, "A known gap on an accepted pair"). The same check shows exclusive-group B's initial grader also rejected its reference. The report leaves both sides out of its headline (0 → 0) and names them in a note. On generated pairs, then, G6h shows no improvement: the initial graders that worked were already strict. Valid alternatives: all 4 usable ones pass (xor-group A and B, disallow-empty A and B). Three were model-written alternatives that broke their own ticket (`valid_alt_actually_wrong`), and one didn't apply.

**Offline replay.** `report/replay_check.txt`: all 6 packages exported by 5 Dec return `"matches": true, "diffs": []` with `FACTORY_OFFLINE=1`. The exclusive-group pair matched on Windows (Heet) and macOS (Dhrumil, every API key unset). The xor-group and count-cap pairs matched on macOS, and so did disallow-empty (6 Dec). On Windows, Urja confirmed side B; side A crashed there on a log-encoding bug (not an evidence difference), fixed on 6 Dec, re-check pending.

**Grader repairs.** Two sides needed one, both after G2 failures. In `conflict-exclusive-group` B, the initial test expected a conflict between two options the demo app doesn't declare as exclusive. In `validation-disallow-empty` B, the initial grader also rejected the correct reference; the repaired grader still misses one held-out wrong patch (above). The other 6 final graders are identical to their initial snapshots. Graders hold 4–8 tests each.

**Blind solver / diagnosis.** `gemini-3.5-flash-lite` on `conflict-exclusive-group`: 0/2 pass, both diagnosed `solver_mistake` with the judge quoting R4 (`report/index.html`). On the golden pair, `deepseekv4.1-flash-1017` and `gemini-3.5-flash-lite` both missed the pivot on both sides (`runs/sensitivity_*.json`). Not run on the other three generated pairs (`solver.json` empty).

**Sensitivity.** Golden pair only: `gemini-3.5-flash-lite` and `deepseekv4.1-flash-1017` each had shared-clause pass 1.0, pivot pass 0.0, labelled `pivot_miss` (`runs/sensitivity_*.json`). DeepSeek's ticket-A patch didn't answer the pivot wrong: it crashed on the probe (`UnboundLocalError`, exit 1). This is a demonstration, not a benchmark.

**Funnel** (`report/index.html`, both machines' `runs/` merged): **54 attempted, 4 accepted, 4 never finished, 46 rejected**. Rejections: realism (G9) 12, contract checks 8, pass-after (G2) 6, identical expectations 4, reference patches 3, held-out patches (stage error) 3, novelty (G8) 3, twin separation (G5) 3, mutants survived (G6) 2, hidden tests (stage error) 1, traceability (G7) 1. In all, 1,189 model calls and $0.64 of paid spend.

**Tests.** 263 fast tests collected on `main` @ `7367fc7` (no Docker, no key) plus 39 Docker/LLM tests. Outbox messages quote 261 and 262 at earlier commits. CI runs the fast suite on every PR, plus a key-free Docker twin-replay of the golden pair.

**Cost.** Paid spend in Heet's log: $0.2198, all Haiku reference calls. Per accepted pair: $0.0182 / $0.0228 / $0.0138 (`meta.json`), or about $0.009 per package. Free-tier calls count as $0.

## 9. Known limitations and manual interventions

**Limitations** (README, design §17):
- One repo, validated end to end.
- The diagnosis judge and the expectation model can be wrong.
- Search only covers the declared grammar.
- LLM mutants approximate real mistakes.
- Sensitivity covers 2 models on 1 pair.
- `mutmut` is not wired in.

**Manual interventions (D-6).** Every human step that changed an accepted pair or its evidence is listed here. The pipeline did everything else.

1. **G6h re-checked after a gate-rule fix: `conflict-exclusive-group` (Heet) and `repetition-count-cap` (Dhrumil).** Both pairs passed G1–G7 and were rejected only by G6h, the held-out measurement, over their "valid alternative" patch:
   - For exclusive-group, the alternatives broke their own tickets. The gate gained the `valid_alt_actually_wrong` rule (the judge confirms that the ticket forbids the alternative's outcome).
   - For count-cap, side A's alternative didn't apply to the pinned repo, so it graded nothing. The gate now counts that as no evidence too.
   - In both cases **only G6h** was re-run with the fixed gate, with no regeneration and no model calls for new artefacts. `state.json` records `g6h_rechecked` with time and reason.
   - These are the only exceptions to "a gate's rejection is final". Dhrumil confirmed keeping both accepted on 5 Dec (M-20261205-heet-4, M-20261205-dhrumil-1). So 2 of the 4 accepted pairs were accepted after a G6h rule change.
2. **Two ticket texts edited by hand: `conflict-exclusive-group` A and B, requirement R4.** "Policy A raises…" became "Click raises…", and "Policy B silently drops…" became "Click silently drops…", because naming a policy hints that a twin exists. Only the solver-visible ticket changed (`packages/*/task.md`, then `tasks/*/instruction.md` via `python -m factory.harbor`). The frozen contract, `task.toml`'s `pivot_requirement`, the tests and the evidence keep the original wording, so replay is unaffected. The renderer now refuses any ticket that names "policy A/B" (`factory/propose/ticket.py`), so new pairs can't repeat this.
3. **Tickets re-rendered after a renderer fix (all 4 pairs).** Every B ticket's Background used to carry policy A's sentence, and titles were cut at the first ".". The renderer was fixed (7b4c0fd), and the accepted tickets were re-rendered from their frozen contracts. `exclusive-group` has no local run on Dhrumil's machine, so the same change was applied to its ticket text; on the other pairs that text route gives exactly the same result as a real re-render. Tests, references and gates are unchanged. `validation-disallow-empty` was generated after the fix.
4. **Re-opened pairs.** Pairs rejected by a *stage error* (cut-off JSON, crashes) were resumed: first by hand-editing `state.json`, later with `--reopen`. Gate rejections were never re-opened, apart from item 1. **No accepted pair was re-opened.** `conflict-xor-group` and `validation-disallow-empty` were each accepted in a single run, and `repetition-count-cap` changed only through item 1.
5. **Prompt and code changes during the batch.** Examples:
   - the realism prompt (3/3 false G9 rejections; 2 re-scored seeds would now pass but stayed rejected);
   - the expect prompt's usage-error line;
   - contract checks (demo app must use the public API; the probe's stdin and env are added to the grammar);
   - a defensive fix in `search.invocations` for malformed grammars.

   So accepted pairs were made by slightly different pipeline versions. Their *evidence* replays exactly, but regenerating them from scratch would not reproduce the same pairs.
6. **The golden pair is hand-made.** Contracts, tickets and references are by Akshat; graders and the weak grader are by Urja; held-out patches are by Heet, with Claude Code. It is a fixture for CI and M1, not a generated task. The website's "3 → 0" and "2 of 2 models" figures come from it.
7. **G9 human sign-off was not done.** G9 marks every accepted pair `needs_human_signoff: true`, but no one recorded a sign-off. The realism scores (all ≥ 3.0 mean) are model judgments only.
8. **Text cleanups on 6 Dec (Dhrumil), after a skeptical-judge read.** Two B tickets listed an open item that belongs to ticket A, though neither B raises an error: xor-group B's "Exact formatting string of the usage error…" and count-cap B's "Custom exit codes for max_count violations". Both lines were removed (count-cap B's "Left to you" section was then empty, so it went too). exclusive-group B's repaired grader lost 11 lines of leftover model reasoning comments ("Wait, the failure in R3/R4 test was…"), replaced by a one-line comment; no code changed. Edited in `packages/`, then `tasks/` rebuilt with `python -m factory.harbor`. Afterwards the replay of all three packages matches its evidence and Harbor scores nop 0.0 / oracle 1.0 on all three tasks.

**Known issues in the accepted tasks (not fixed):**
- G6h side B of `validation-disallow-empty`: the final grader accepts 1 held-out wrong patch, which checks for empty values before type coercion while R1 says after (measurement only; `docs/m1.md`, "A known gap on an accepted pair").

**Packaging.** Two forms of each task. `tasks/<name>/` is the Harbor 0.25 deliverable: `instruction.md` (the ticket), `task.toml` (repo, 40-char `base_commit`, BSD-3-Clause licence, twin task, pivot clause), `environment/` (the sandbox's digest-pinned base image and hash-locked requirements, click cloned at the commit), `solution/` (reference patch + `solve.sh`), `tests/` (hidden feature tests, `fail_to_pass.json` = the `test_new__*` tests, `pass_to_pass.json` = the `test_preserved__*` tests plus click's 2,404 passing suite tests, `test.sh`, `grade.py`). The verifier first restores click's `tests/` and `pyproject.toml` to the base commit and deletes any added `conftest.py`/pytest config, so an agent cannot raise its score by editing tests. `packages/<name>/` keeps the full evidence bundle (mutants, held-out patches, logs) for offline replay.

## 10. How to reproduce

```bash
# setup (Python 3.12, git, Docker running)
uv venv -p 3.12 .venv && uv pip install -p .venv -e '.[dev,llm]'

# fast tests: no Docker, no key
.venv/bin/python -m pytest
# sandbox tests incl. golden twin replay (first run builds the pinned image, ~2 min)
.venv/bin/python -m pytest -m docker
# M1 end to end (needs model keys, or FACTORY_OFFLINE=1 with a filled cache)
.venv/bin/python -m pytest -m "docker and llm" tests/validate/test_m1.py -v

# re-check every exported package with zero model calls
for p in packages/click-*; do FACTORY_OFFLINE=1 .venv/bin/python -m factory replay "$p"; done
#   (or: sh packages/<pkg>/evaluator/replay.sh) -> expect {"matches": true, "diffs": []}

# rebuild the static evidence report from runs/
.venv/bin/python -m factory report --out report/index.html

# generate new pairs (needs keys: cp .env.example .env)
.venv/bin/python -m factory generate --family conflict --pair-id my-pair
.venv/bin/python -m factory generate --family conflict --pair-id my-pair --reopen   # after a stage error
.venv/bin/python -m factory evaluate my-pair --models gemini-3.5-flash-lite
.venv/bin/python -m factory export --all --out packages
python -m factory.evaluate.sensitivity <model> [pair_id ...]

# break-the-grader demo (Docker, no model calls)
sh demo/run_demo.sh

# Harbor tasks and validation (judges' matrix)
python -m factory.harbor                      # packages/ -> tasks/ (Docker, no model calls)
uv pip install harbor==0.25.0
harbor run -p <task> -a nop    -k 1 -o <out> --no-delete -y   # expect reward 0.0
harbor run -p <task> -a oracle -k 1 -o <out> --no-delete -y   # expect reward 1.0
```

Replay builds the pinned image (`docker/click.Dockerfile`) and needs network only to fetch the base image and click checkout. All tests themselves run with `--network none`.
