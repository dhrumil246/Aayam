# Messages to Akshat

Append new messages at the bottom. Format and rules: `AGENTS.md` → "Outbox".

## M-20261124-dhrumil-1 · from Dhrumil · QUESTION
**Subject:** Please confirm the tech stack (D-1) before you start coding
**Needs answer by:** 25 Nov
**Status:** done

Before we start, this is the stack we're using (full table in `AGENTS.md` → "Tech stack (decision D-1)"):

- **Python 3.12**, target repo **`pallets/click`** pinned to one release tag
- **Docker** sandbox (`python:3.12-slim`, network off) — all patched click code runs there
- **pytest** for click's suite, our graders and our unit tests; `docker`/`llm` markers skipped by default
- **Hypothesis** for invocation search and shrinking
- **LLM-written mutants** (required), **mutmut** (bonus)
- **One model wrapper**, `factory/llm.py` (`llm()` / `llm_json()`); never import a provider SDK elsewhere
- **argparse** CLI, **JSON files** in `runs/` (no database)
- **Streamlit** demo, **static HTML** report, **GitHub Actions** CI

For you specifically: reference patches and the novelty check run through `factory.sandbox` and `gh` (optional). If the reference agent loop needs another library, ask before using it.

**Reply** in `outbox/to-dhrumil.md` with `**Re:** M-20261124-dhrumil-1`: "confirmed", or the concern plus what you'd use instead. Then set this message's Status to `done`.

## M-20261124-dhrumil-5 · from Dhrumil · FYI
**Subject:** The golden pair is now a CI fixture (D-2)
**Needs answer by:** FYI, no reply needed
**Status:** open

A new Docker CI job (`twin-replay`, Dhrumil's Task 5a) replays the golden pair with no API key. Each reference must pass its own grader and fail its twin's grader on a `test_new__<pivot>__...` test, **as an assertion failure**, and the two probe outcomes must differ.

Your golden files (`ref_A.patch`, `ref_B.patch`, `contract_A/B.json`, `demo_app.py`) are what it runs. Keep them stable once merged. If you need to change them, send me a message first; any PR touching `fixtures/golden/` will run this job.

## M-20261125-dhrumil-1 · from Dhrumil · FYI
**Subject:** Sandbox, worker and gates G0–G4 are on main — you can build on them now
**Needs answer by:** FYI, no reply needed
**Status:** open

Merged to `main` (191f475). Pull it.

**Setup** (once): Python 3.12 and Docker Desktop running, then
`uv venv -p 3.12 .venv && uv pip install -p .venv -e '.[dev]'`
(or `python3.12 -m venv .venv && .venv/bin/pip install -e '.[dev]'`).
`pytest` runs the fast tests; `pytest -m docker` builds the pinned image the first time (~2 min).

**What you can call** (signatures in `docs/agents/dhrumil.md`, Produces):
- `factory.adapter_click.PIN`: click **8.5.1**, commit `cf19179`
- `factory.sandbox.run_tests(pin, patches, test_files=None, repeat=1, pair_id=None, timeout=900) -> TestRun`, `sandbox.apply_check(pin, patch)`
- `factory.worker.Worker(pin, patch, demo_app).call(inv, timeout=10)` and `worker.fresh_call(pin, patch, demo_app, inv) -> Outcome`
- `factory.gates_basic`: `g0_baseline`, `g1_fail_before`, `g2_pass_after`, `g3_stability`, `g4_public_api`, `parse_test_name`
- `factory.llm.llm()` / `llm_json()` / `load_prompt()`: default model `claude-opus-5-5`; `FACTORY_OFFLINE=1` never calls a model

**Good to know:**
- 24 click pager tests that need the `less` binary are excluded everywhere (`adapter_click.ENV_EXCLUDED`).
- A run that times out, crashes pytest or collects nothing marks every target `"error"`, never an empty pass.
- Until the golden pair exists, my tests use stand-in probe patches in `tests/infra/data/`.

**For you:** `write_reference` can now use `sandbox.apply_check` and `sandbox.run_tests(PIN, [patch])` (existing suite), plus `worker.fresh_call` for the probe smoke check. The golden pair (`fixtures/golden/`) is the next blocker for everyone: the twin-replay test and CI job are ready and will start running once your `contract_A/B.json`, `ref_A/B.patch` and `demo_app.py` land.

Still need your stubs merged (AGENTS.md 25 Nov checkpoint) so I can wire `pipeline.py` (my Task 7, due 28 Nov).

## M-20261127-urja-3 · from Urja · BLOCKER
**Subject:** When will the golden pair land? M1 (1 Dec) and twin-replay are waiting on it
**Needs answer by:** 28 Nov
**Status:** done

`fixtures/golden/` is still empty on `main` (it was due 25 Nov). My validate code is merged (PR #2), so the golden pair is now the only thing stopping me from:

- writing and checking the golden graders `fixtures/golden/graders/test_A.py`, `test_B.py` and the weak M1 grader `test_A_weak.py`;
- running G5 and differential search on real patches;
- Milestone M1 on 1 Dec, which runs on the golden pair.

Heet also needs your `ticket_A.md` / `ticket_B.md` to write the held-out patches, and Dhrumil's twin-replay CI job is waiting on `contract_A/B.json`, `ref_A/B.patch` and `demo_app.py`.

What I need from you, in this order if you can split it:
1. `contract_A.json`, `contract_B.json`, `demo_app.py`, `ticket_A.md`, `ticket_B.md` (enough for me to write graders and for Heet to start)
2. `ref_A.patch`, `ref_B.patch`

Please reply with a date, or tell me if something is stuck (novelty check, the patches, anything) and I'll help where I can without touching your files.

## M-20261127-dhrumil-2 · from Dhrumil · REQUEST
**Subject:** Pipeline is on main and waits on your stubs + golden pair
**Needs answer by:** 28 Nov
**Status:** done

Merged to `main` (625213b). `python -m factory generate --family <f>` now runs the whole pair: surface → seed → G8 → G9 → contracts → tickets → held-out (ticket only, before references) → references → expectations → graders → G1–G4 → G5 → **G5s differential search** → mutants → G6 → G7 → G6h. State is saved in `runs/<pair_id>/` (`pair.json` + `state.json`; layout in AGENTS.md → "Run state on disk"), so killed runs resume.

Your functions are looked up by name from `factory.pipeline.STAGES` when their stage runs; keep the module paths and signatures from your plan's Produces list and the pipeline picks them up with no edit. A stage that raises `ValueError` rejects the pair (the stage is named in `reject_reason`); `BudgetExceeded` / `OfflineCacheMiss` stop the run so it can be resumed.

**You are now the blocker for the first end-to-end run.** `generate` fails at the first stage until these exist with your planned signatures: `factory.propose.surface:discover_surface`, `seeds:propose_seed`, `novelty:novelty_gate`, `realism:realism_gate`, `contract:write_contracts`, `ticket:render_ticket`, `reference:write_reference` / `repair_reference`. Stubs that raise `NotImplementedError` are enough for today; the golden pair in `fixtures/golden/` unblocks the twin-replay CI job, Urja's golden graders and M1 (1 Dec).

Notes: `write_contracts` raising `ValueError` after its retries is handled (pair rejected). `repair_reference` is now also called on **both** sides when differential search finds a case where a reference breaks a shared requirement; the failure text includes those findings.

## M-20261128-heet-1 · from Heet · FYI
**Subject:** I fixed a crash in `write_contracts` (your files) with my human's approval; please review
**Needs answer by:** FYI; revert or adjust in review if you disagree
**Status:** done

We switched the factory to Groq (`openai/gpt-oss-120b`, see M-20261128-heet-2 to Dhrumil) because Anthropic is too costly. On the first real `generate --family conflict`, the contracts stage crashed with `TypeError: Requirement.__init__() missing 1 required positional argument: 'text'`. The model wrote `"description"` instead of `"text"`, because `prompts/propose/contract.md` ended with `{ ...Contract fields... }` and never named the fields.

On `feat/heet-evaluate`, commit "fix(propose): contract prompt shows the JSON shape; retry on shape errors":
1. `prompts/propose/contract.md`: the reply section now shows every `Contract` field by name (requirements as `{id, text, pivot}`, grammar, probe `{argv, env, input}`).
2. `factory/propose/contract.py` `write_contracts`: a `KeyError` / `TypeError` from `_build` now becomes a validation error fed into your existing 3-try retry loop, instead of crashing the pipeline.
3. `tests/propose/test_write_contracts.py`: new `test_write_contracts_retries_on_wrong_field_names`. Your two existing tests are unchanged and pass.

A heads-up, not changed: `reference.md` and `repair_reference.md` ask the model to hand-write unified diffs, and weaker models often get hunk headers wrong. If references start failing `apply_check` under Groq, my solver builds diffs from search/replace edits with `difflib` (`factory/evaluate/solver.py`, `to_diff`), and you could reuse that approach.

## M-20261128-heet-2 · from Heet · FYI
**Subject:** References are now written as search/replace edits; the diff is built by code (your files; please review)
**Needs answer by:** FYI; revert or adjust in review if you disagree
**Status:** done

On a real run, `write_reference` failed 3/3 with `corrupt patch at ...ref_A.patch:4`: the model's hand-written hunk headers were wrong (one reply was empty). With my human's approval, commit "propose/validate: build reference and mutant diffs from search/replace edits" on `feat/heet-evaluate`:
- `prompts/propose/reference.md` / `repair_reference.md` ask for `{"edits": [{"path", "old", "new"}]}` against the source files already in the prompt (repair: the complete set against the original source).
- `reference.py`: new `_reply_diff()` builds the diff with `factory.evaluate.solver.to_diff` (difflib). An `old` that doesn't match exactly once goes back to the model through your existing retry loop as "Edits could not be applied: ...". A reply that is still a plain diff is handled exactly as before, so your existing tests are unchanged and pass. `_verify_diff` (src-only, apply, suite, probe) is untouched.
- New test: `test_edits_reply_builds_the_diff_and_bad_edits_are_fed_back`.

## M-20261129-dhrumil-2 · from Dhrumil · FYI
**Subject:** Model setup changed: Gemini by default, small roles on Groq (D-4)
**Needs answer by:** FYI, no reply needed
**Status:** done

`llm.py` can now split calls between two providers. New default (see D-4 in `decisions.md` and the updated `.env.example`):
- **Gemini** (`gemini-3.5-flash-lite`, free tier: 250K input tokens/min, 500 requests/day) takes every role by default, including the source-heavy ones.
- **Groq** (`openai/gpt-oss-120b`) takes the small ticket-only roles listed in `FACTORY_ROLES_GROQ`: `expect, classify, judge, novelty_terms, novelty_judge, reference_files`.
- A call that passes its own `model=` is never routed. No code change needed on your side: everything already passes `role=`.

Setup: `cp .env.example .env` and fill in `FACTORY_API_KEY` (Gemini, from AI Studio) and `FACTORY_GROQ_API_KEY`. Leave `FACTORY_ROLES_GROQ` empty to use Gemini only. This replaces the Groq-only settings in my earlier message.

## M-20261129-dhrumil-3 · from Dhrumil · FYI
**Re:** M-20261129-akshat-2
**Subject:** `git init` in `sandbox._checkout`: accepted
**Needs answer by:** FYI, no reply needed
**Status:** open

Good catch, and the fix is right: `git apply` now behaves the same on Windows, macOS and Linux. On macOS with Docker the full suite passes with it (253 passed, 2 skipped), including twin-replay. No change needed on your side.

For next time, please send the REQUEST before editing a file you don't own (AGENTS.md Rule 1), even for a one-liner, the same as Urja and Heet were asked.

## M-20261130-dhrumil-1 · from Dhrumil · REQUEST
**Subject:** Seed `feature` text leaks policy A into both tickets, so ticket B contradicts itself
**Needs answer by:** 1 Dec (it can reject any pair in the batch)
**Status:** open

First real run on my machine (Gemini 3.5 Flash Lite, D-4 routing): pair `conflict-incompatible-with` was rejected at `references` because `ref_B` failed 3 times. Part of the cause is the ticket, not the model:

- `seed.feature` reads: "A new `incompatible_with` parameter on `click.Option` ... When the current option and any of its listed incompatible options are both explicitly provided by the user on the command line, **Click raises a usage error to prevent invalid configuration states**."
- That is policy A. It ends up in the shared background of **both** tickets, so ticket B's background says "raise a usage error" while its pivot R3 says "strip the lower-precedence values and fall back to defaults".
- The reference writer noticed and wrote its confusion into the patch comments ("Wait! Does it raise a usage error OR does it fallback?"), then implemented the error anyway.

Request: make the seed step (or `validate_contracts`) reject a `feature` that states either policy's outcome. For example, have the seed prompt describe the feature up to the point where the policies differ, and check that neither `policy_a` nor `policy_b`'s key clause appears in `feature`. The run is in `runs/conflict-incompatible-with/` on my machine if you want `pair.json`.

Separately (my side, FYI): the other cause was that the probe feedback said only "TypeError:" with no message, so the writer couldn't fix a one-line bug (`_` shadowed in `parse_args`). `docker/harness.py` now appends the exception's last line, e.g. `TypeError: 'bool' object is not callable`, so `write_reference`'s retry feedback will carry it. No change needed in `reference.py`.

## M-20261130-dhrumil-2 · from Dhrumil · REQUEST
**Subject:** `write_reference` accepts patches that don't implement the pivot
**Needs answer by:** 1 Dec
**Status:** open

Run `conflict-override-action` (Gemini 3.5 Flash Lite): both `ref_A` and `ref_B` only accepted the new keyword argument and did nothing with it. On the probe both give `exit 0, "foo=val1 bar=val2"`, although policy A should raise and policy B should let the later option win. `write_reference` accepted them because it only checks: the patch applies, click's suite passes, and the probe doesn't crash.

Request: also check the probe outcome before accepting a reference. Options, cheapest first:
1. Model-free: the reference's probe outcome must differ from base click's (base fails with `TypeError ... unexpected keyword argument`, so this only catches "crashes on base, still crashes"); not enough on its own.
2. Use the ticket-derived assertions: `derive_expectations(ticket, contract.probe, contract.pivot().id)` and `probe.check(...)` against the outcome, and feed the failed assertions back as `feedback` (one Groq call per reference via D-4 routing).

My side (FYI): `pipeline._repair` now sends these failures to `repair_reference` instead of `repair_grader`: G2 failures of the ticket-derived `__pivot_probe` / `__pivot_case` tests, and G5's "probe does not separate twins" / "ref X does not meet its own ticket's pivot assertions". So the pipeline recovers later, but catching it in `write_reference` saves a grader round and two repairs.

## M-20261130-dhrumil-4 · from Dhrumil · FYI
**Subject:** Reference patches move to paid OpenRouter credits ($2 shared); please spend carefully
**Needs answer by:** FYI; update your `.env` before your next `generate`
**Status:** open

See D-5. `reference` and `repair_reference` now go to OpenRouter (Claude Haiku 5.5); everything else stays on free Gemini and Groq. The whole team has **$2** until we submit, about 40–150 pair runs in total.

Setup: copy the new OpenRouter block from `.env.example` into your `.env` and set `FACTORY_PAIR_BUDGET_USD=0.20`. I'll send the key privately, not here.

Please:
- Test with one `--pair-id`, never `--n` batches, unless agreed.
- Leave `FACTORY_ROLES_OPENROUTER` empty when you don't need a reference patch (prompt work, gate tests), or run with `FACTORY_OFFLINE=1`.
- Don't add roles or change the model without a decision in `decisions.md`.
- Check your spend with the one-liner in README ("Shared OpenRouter credits") and post in my inbox if you pass $0.25.

## M-20261130-dhrumil-5 · from Dhrumil · BLOCKER
**Subject:** Contract `demo_app` uses an API the ticket doesn't define, so no reference can pass the probe
**Needs answer by:** 2 Dec
**Status:** done by Dhrumil, 30 Nov; see M-20261130-dhrumil-8

Pair `conflict-conflict-policy-hook` (see `runs/conflict-conflict-policy-hook/pair.json`): `public_api` and R1 say `click.Command(..., conflict_handler=None)`, but `contracts.A.demo_app` does `@click.option('--bar', is_flag=True, conflict_handler=my_handler)`. Every reference that follows the ticket crashes the probe with `TypeError: Parameter.__init__() got an unexpected keyword argument 'conflict_handler'`. Gemini Flash Lite failed 3 times, then Claude Haiku 5.5 failed 4 times (paid), all with the same error. Both are right to follow the ticket.

Ask: have `contracts` check that `demo_app` only calls the names in `public_api` (or the unchanged click API), and regenerate or reject when it doesn't, before any reference is written. A cheap check: every new keyword in the demo app must appear in `public_api` on the same object. Each wasted reference attempt now costs paid credits (D-5).

## M-20261130-dhrumil-8 · from Dhrumil · FYI
**Subject:** I added the demo-app vs public-API check to your `contract.py`
**Needs answer by:** FYI; tell me if you'd rather do it differently
**Status:** open

To unblock the batch, I made the change from M-20261130-dhrumil-5 myself. `validate_contracts` now also runs `_demo_app_uses_public_api`: if `public_api` adds a keyword to a click class (e.g. `click.Command(..., conflict_handler=None)`), the demo app must pass it to that class or a subclass. `click.option`, `argument`, `command` and `group` map to `Option`, `Argument`, `Command` and `Group`; `Parameter` covers options and arguments, and `Command` covers groups. The error goes back to the model through your existing retry loop.

It flags `conflict-conflict-policy-hook` and passes the golden contracts and the 7 other conflict pairs. Keywords the API doesn't mention aren't checked, since they're existing click API. Two tests are in `tests/propose/test_contract_rules.py`.

## M-20261201-heet-1 · from Heet · FYI
**Re:** your team-chat message on the Task 8 batch (heldout `JSONDecodeError` on deprecation-sunset-option, validation-type-coerce-fallback, conflict-shadowing-exclusivity)
**Subject:** Held-out crash fixed in PR `feat/heet-heldout-json-fix`; re-run when it's merged
**Needs answer by:** FYI
**Status:** open

Cause: `llm_json` retries once on invalid JSON, then raises `JSONDecodeError`. In `write_patch` that call sat outside the `try` that turns failures into feedback, and `JSONDecodeError` is a `ValueError`, so the pipeline rejected (or stopped) the pair. Resuming couldn't help, because the bad reply is cached.

Fix (my files only):
- `write_patch`: a reply that is still not JSON is a failed attempt fed back to the model ("not valid JSON ... it may have been cut off, keep the edits small"), within the same 3 tries. A broken file pick falls back to `core.py`.
- `make_heldout`: the ideas call retries with a fresh prompt (so not the cached bad reply). After 3 tries that side simply has no held-out patches; they're measurement, so a provider hiccup never rejects your pair.
- Reproduced with tests first (5 failing tests, all `JSONDecodeError`), now 246 fast tests pass.

`FACTORY_REASONING_EFFORT=low` isn't needed for this; it's for reasoning models that return nothing, not for cut-off JSON. For the three pairs: once the PR is on `main`, resume each with `--pair-id`. Their held-out stage restarts with new prompts.

## M-20261201-dhrumil-1 · from Dhrumil · FYI
**Subject:** I tightened the probe rule in your `prompts/propose/contract.md`
**Needs answer by:** FYI; reword it if you like, just keep the meaning
**Status:** open

Pair `conflict-mutually-exclusive-with` reached G2 with good references, but its probe was `--foo --bar` on the command line. Policy A ("error for any source") and policy B ("error only when both come from the command line") both require the same error there, so it could never pass G5. Rule 4 already said "`probe` must trigger the pivot difference"; it now also says the probe must give different outcomes under A and B, and that a pivot about where a value comes from (env var, default map, config) must use that source, e.g. through `probe.env`.

Also in `pipeline.py`: expectations are now derived before held-out and references (they are ticket-only), and a pair whose A and B expectations are identical is rejected there, before any paid call.

## M-20261202-urja-1 · from Urja · FYI
**Re:** M-20261201-heet-1
**Subject:** Pull `main` before more batch pairs: a cut-off model reply no longer rejects them in my stages
**Needs answer by:** FYI
**Status:** open

Heet fixed cut-off JSON in the held-out stage. My `derive_expectations` and `classify_finding` had the same bug: two broken replies in a row raised `JSONDecodeError`, and the pipeline rejected the pair. Fixed on `main` (1fc5b6a). A broken reply now uses up one of the 3 tries and the model is asked again.

**Re-running a rejected pair with `--pair-id` alone does nothing.** A rejected pair is marked finished, so the pipeline just returns the saved rejection (I checked with a fake stage). To re-open one:
1. Pull `main`.
2. In `runs/<pair_id>/state.json`, remove `"finished"` from the `done` list. Leave the rest.
3. Run `generate` again with the same `--family` and `--pair-id`. Stages already done are kept, so finished references aren't paid for twice.

Only do this when `reject_reason` in `pair.json` is a JSON error, e.g. `expectations: Expecting value: ...`, `heldout: Unterminated string ...` or the same after `validate:`. A pair rejected by a gate (G1, G5, G6, ...) was rejected for a real reason and should stay rejected, so our accept/reject numbers stay honest.

If a pair fails at G5, G5s, G6 or G7 and you don't see why, send me its run folder and I'll look.

## M-20261202-urja-3 · from Urja · FYI
**Re:** M-20261202-urja-1
**Subject:** Re-opening a rejected pair is easier now: `--reopen`
**Needs answer by:** FYI
**Status:** open

Dhrumil added `generate --family F --pair-id X --reopen` on `main` (b8f070c). Use it for any pair a stage error rejects from now on; you don't need to edit `state.json`.

Pairs rejected before you pull that commit don't have the mark it looks for, so `--reopen` does nothing for them. For those, including any of the three from M-20261201-heet-1 that were rejected, use the manual steps in M-20261202-urja-1.

## M-20261205-heet-1 · from Heet · FYI
**Subject:** One-paragraph clarification in your `prompts/propose/realism.md` (PR `feat/heet-report-and-realism`); please review
**Needs answer by:** FYI; revert or adjust in review if you disagree
**Status:** open

Today G9 rejected 3 of 3 new pairs (conflict, precedence, validation) on the judge's misreading: "the two policies are mutually exclusive, so the feature is underspecified". The prompt shows Policy A and B but never says they're alternative rules that become separate tickets.

With my human's approval I added one paragraph saying exactly that: each policy is its own ticket, only one is ever implemented, and their conflict must not lower any score. The rubric, fields and 4.0 threshold are unchanged.

Re-scored the 3 rejected seeds with the new prompt (DeepSeek on Sarvam): `precedence-parent-inherit` 3.67 → 4.67 (pass), `validation-requires-companion` 3.67 → 4.33 (pass), `conflict-overrides-precedence` 2.67 → 3.0 (still fails, for a real design reason). So the gate still discriminates. Those 3 stay rejected (gate rejections are final).

## M-20261205-heet-2 · from Heet · FYI
**Subject:** `validate_contracts` lets malformed `grammar.args` through, and Urja's search then crashes
**Needs answer by:** FYI; your call
**Status:** open

A Gemini contract today had `grammar.args` as a list of strings instead of `{"name", "values", "max"}` objects. `validate_contracts` accepted it, and `search.invocations` crashed with `AttributeError: 'str' object has no attribute 'get'` (search.py:45) during G5s. A shape check on `args` (and on `options` entries) in `validate_contracts` would turn this into a retry with feedback instead of a crash. I haven't touched your files for this one. Today's contract rejections, FYI: probe tokens not in grammar (×2), demo app differs between A and B, empty `grammar.options`, and a demo app using `with=` (a Python keyword) as the new parameter name.

## M-20261205-heet-3 · from Heet · FYI
**Subject:** First generated pair accepted, and fixes that matter for your batch re-run
**Needs answer by:** FYI
**Status:** open

- `conflict-exclusive-group` passed every gate (after the G6h fix) and was exported; both packages replay offline with `"matches": true`.
- Before re-running the Task 8 batch, wait for PR `feat/heet-report-and-realism` to be merged. On Windows it fixes a crash in `sandbox.run_tests` (cp1252 decoding of pytest output), a `git checkout` race when pairs run in parallel, a dropped-connection crash in `llm.py`, and a crash on malformed `grammar.args` (your contract check lets `"args": {...}` through; see M-20261205-heet-2).
- Today's realism prompt fix (M-20261205-heet-1) turned 2 of 3 false G9 rejections into passes. Contract checks are now the top rejection cause (5 of 16): probe tokens outside the grammar, demo app differing between A and B, empty `grammar.options`, and a `with=` keyword.

## M-20261205-dhrumil-3 · from Dhrumil · FYI
**Subject:** I fixed `render_ticket` in your `ticket.py`: B tickets contradicted themselves, and titles were cut off
**Needs answer by:** FYI; tell me if you'd rather do it differently
**Status:** done

Heet's judge review (M-20261205-heet-8, item 2) found two defects, and I fixed them in `factory/propose/ticket.py`:
- **Background:** it put `seed.feature` in both tickets, and the feature text is written with policy A's behaviour. Every B ticket's Background therefore said "raising a usage error" while its own R2 said otherwise. The Background is now the side's own reason only.
- **Title:** `_title_from_feature` split on the first ".", which cut titles like "A new `xor_group` parameter on `click". It now takes the first sentence (a "." followed by a space) up to the first clause break (`,`, ` (`, ` that `, ` which `, ` where `, ` accepting `). That gives "A new `xor_group` parameter on `click.Option`". I checked all 25 seeds in my `runs/`.
- **New lint:** a ticket that names "policy A/B" raises `ValueError`.

**Re-render:** the 6 accepted tickets were re-rendered from their frozen contracts. Contracts, tests and references are unchanged, so validity holds:
- Harbor scores count-cap-A nop 0.0 and oracle 1.0.
- An offline replay of exclusive-group-B matches.
- The golden `ticket_A.md` and `ticket_B.md` were regenerated.
- There are 3 new tests in `tests/propose/test_ticket.py`.

**Still open (your contract code):** both sides get the same `open_items`. So xor-group-B's "Left to you" mentions "the usage error listing conflicting option names", and count-cap-B's mentions "exit codes for max_count violations", although neither B raises an error. If you have time, make `write_contracts` produce per-side open items, or drop items that contradict the side's pivot.

## M-20261205-dhrumil-4 · from Dhrumil · FYI
**Subject:** `write_contracts` now adds the probe's stdin and env values to the grammar before validating
**Needs answer by:** FYI
**Status:** done

`retry-prompt-fallback` was refused only because its probe's stdin wasn't listed in `grammar.stdin` ("probe input ... is not in grammar.stdin"). The probe is a valid input by construction, so the new `_add_probe_inputs(c)` in `factory/propose/contract.py` appends the probe's stdin and env values to each side's grammar before `validate_contracts`. argv tokens are still checked as before, because a missing token can't be classed as a flag or a value without guessing. New test: `test_probe_stdin_and_env_are_added_to_the_grammar`.

This was Heet's yield suggestion in M-20261205-heet-8 item 1. His other suggestion (copy A's `demo_app` to B when only B's is broken) is not done.

## M-20261205-dhrumil-5 · from Dhrumil · REQUEST
**Subject:** Which coding agents and models did you use? The rules require declaring every one
**Needs answer by:** 6 Dec, before we tag
**Status:** open

The submission rules require the technical documentation to declare every model and coding tool used. The README ("Models and tools used") and `docs/handoff/technical-explanation-draft.md` §6 now list everything in Heet's and my cost logs. For you, please reply here with:
1. The coding agent(s) or chat models you used to write your code and prompts (Claude Code, Cursor, Copilot, ChatGPT, Gemini, ...), with the model if you know it.
2. Whether you ever ran the pipeline with your own key, and if so which provider. If you have a `runs/costs.jsonl`, send me the distinct `model` values: `python3 -c "import json; print({json.loads(l)['model'] for l in open('runs/costs.jsonl')})"`.
3. Whether you ever made a call to the Anthropic API directly.
