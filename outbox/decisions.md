# Decisions

Append-only. Each entry: id, date, what was decided, who agreed. Supersede with a new entry; never edit an old one.

## D-1 · 2026-11-24 · Tech stack
**Decided:** the stack in `AGENTS.md` → "Tech stack (decision D-1)": Python 3.12, `pallets/click` pinned, Docker sandbox, pytest, Hypothesis, LLM mutants (+ mutmut bonus), one `factory/llm.py` wrapper (provider via `FACTORY_PROVIDER`), argparse CLI, JSON files in `runs/`, Streamlit demo, static HTML report, GitHub Actions CI.
**Agreed by:** Dhrumil (proposed). Akshat, Urja, Heet: please confirm via `to-dhrumil.md` (see M-20261124-dhrumil-1 to M-20261124-dhrumil-3).
**Still open:** model provider and credit amount.

## D-2 · 2026-11-24 · CI replay, pinning and model-free replay
**Decided:** additions to D-1 after a stack review.
1. CI keeps the fast, key-free `pytest` job and adds a Docker `twin-replay` job with no secrets. It replays the golden twin pair: each reference passes its own grader and fails its twin's grader on the named pivot requirement (as an assertion), and the two probe outcomes differ. Owner: Dhrumil (Task 5a). Triggers: changes to the runner, gates, export, `factory/validate/`, `docker/` or `fixtures/golden/`.
2. Reproducibility: click commit SHA, base image by `@sha256` digest and a hashed `docker/requirements.lock`, recorded in `factory/pin.json` and `docker/`. Owner: Dhrumil (Task 3).
3. `replay` never imports `factory.llm`; the CLI and Streamlit evidence screens share `export.replay`. Owner: Heet (Task 7).
4. Unchanged and reconfirmed: expected outcomes come from the ticket's rule as semantic assertions, not whole output strings. mutmut stays optional; held-out wrong patches remain the headline evidence.
**Agreed by:** Dhrumil.

## D-3 · 2026-11-28 · Model provider
**Decided:** closes D-1's open "model provider" item. `factory/llm.py` keeps Anthropic as the default and also speaks to Groq (`FACTORY_PROVIDER=groq`) and any OpenAI-compatible chat API (`FACTORY_PROVIDER=openai-compatible` plus `FACTORY_BASE_URL`), over stdlib `urllib` with no new dependency. Retries on HTTP 429/503 and dropped connections. Non-Anthropic models missing from `PRICES` are costed at $0, so the per-pair budget cap does not limit them. When not on Anthropic, set `FACTORY_MODEL_DEFAULT` to that provider's model id. Env vars documented in README.
**Why:** Anthropic is too costly for the team budget.
**Agreed by:** Heet (proposed, M-20261128-heet-2), Dhrumil.

## D-4 · 2026-11-29 · Split model calls between Gemini and Groq
**Decided:** the default provider for the batch is Gemini (`FACTORY_PROVIDER=openai-compatible`, Gemini's OpenAI-compatible URL, `gemini-3.5-flash-lite`): its free tier allows 250K input tokens a minute and 500 requests a day, so it can take prompts that include click source code. Small, ticket-only roles go to Groq (`openai/gpt-oss-120b`) through `FACTORY_ROLES_GROQ`: `expect, classify, judge, novelty_terms, novelty_judge, reference_files`. Groq's free plan allows only 8K tokens a minute, so source-heavy roles (reference, mutant, grader, solver, ...) must stay on Gemini. A call that names its own model (solver, held-out, sensitivity) is never routed. Template in `.env.example`.
**Why:** about 1,500 free requests a day combined instead of 500, and expectations come from a different model than the references, which lowers the risk of a misreading both share.
**Note:** model ids are part of the cache key, so `FACTORY_OFFLINE=1` re-runs need the same routing settings. Package replay (`export.replay`) is unaffected. Gemini's free tier may use prompts to improve Google products; use a paid key for the final batch if that matters.
**Agreed by:** Dhrumil.

## D-5 · 2026-11-30 · Paid OpenRouter calls only for reference patches
**Decided:** `reference` and `repair_reference` go to OpenRouter (`anthropic/claude-haiku-5.5`) through `FACTORY_ROLES_OPENROUTER`, on $2 of shared team credits that must last until submission. Every other role stays on D-4's free Gemini and Groq split. `.env.example` sets `FACTORY_PAIR_BUDGET_USD=0.20`. Rules for using the credits are in README ("Shared OpenRouter credits"). NVIDIA NIM is not used: MiniMax M3.1 Flash stalled on our 43K-token prompts unless streamed and was very slow under load.
**Why:** across 8 conflict runs Gemini Flash Lite wrote no-op reference patches or couldn't fix its own bug even with the full traceback. Haiku 5.5 costs about $0.005 per reference call. Antigravity (100 free requests a day) only supports Gemini's Interactions API, not the chat API we use.
**Note:** changing the model or adding paid roles needs a new decision here.
**Agreed by:** Dhrumil.

## D-6 · 2026-12-05 · Manual interventions are logged, not hidden
**Decided:** every human step that changed an accepted pair or its evidence is listed in the technical explanation (§9, "Manual interventions"):
- the G6h-only re-checks of `conflict-exclusive-group` and `repetition-count-cap` after G6h rule fixes, both kept accepted;
- the hand edit of R4 in the two exclusive-group tickets ("Policy A/B" became "Click");
- the re-render of all accepted tickets after the renderer fix;
- the re-opens after stage errors (no accepted pair was re-opened);
- the hand-made golden pair;
- the G9 human sign-off, which was not done.

Gate rejections stay final; a G6h re-check after a rule fix is the only exception, and it is recorded in `state.json` as `g6h_rechecked`.
**Why:** the rules ask for documented manual fixes, and judges weigh automated reliability over manual correction. A judge who found these only in `outbox/` would read them as goal-post moving.
**Agreed by:** Dhrumil.

## D-7 · 2026-12-06 · One app for the story, demo and evidence
**Decided:** `python -m factory ui` runs one Streamlit app (`factory/ui/main.py`, `FACTORY_OFFLINE=1`, port 8501) with five pages:
- Story (`story`);
- How to use (`guide`);
- Try it (`try`);
- Full demo (`demo`, Heet's `demo/app.py`, run unchanged);
- Evidence (`evidence`).

It is additive: the website, the report and `demo/run_demo.sh` keep working on their own. Only `main.py` calls `st.set_page_config` and builds `st.navigation`, and pages link to each other by `url_path` only. Pages that aren't written yet are left out of the menu, so the app runs at every stage.
**Ownership:** Dhrumil owns `factory/ui/__init__.py`, `main.py`, `pages/story.py`, `pages/evidence.py` and `.streamlit/`. Urja owns `factory/ui/shared.py`, `inputs.py`, `pages/guide.py`, `pages/try_it.py` and `tests/ui/`. Heet's `demo/` and `factory/report/` are unchanged. The ownership is also in `AGENTS.md`.
**Why:** today a reviewer has to start three servers and guess which to open first.
**Agreed by:** Urja (proposal, M-20261206-urja-2), Dhrumil.

## D-8 · 2026-12-06 · The app opens on the engineer's flow
**Decided:** `python -m factory ui` opens on a new Factory page (`factory/ui/pages/factory.py`, data in `factory/ui/flow.py`):
- a left rail with every saved run (accepted, unfinished, rejected);
- five steps for the selected pair: Request, Tickets, Generate, Evidence, Ship.

Navigation moves to the top bar. The D-7 pages stay, unchanged, under **More**. The sidebar pair picker now shows only on those pages.
- **Recorded runs** replay offline.
- **`--live`** sets `FACTORY_LIVE=1` and lets the New feature screen start `python -m factory generate`. Not tried with real model calls yet.
- **Ship's "Rebuild and compare"** rebuilds the Harbor tasks in a temporary folder and compares them with `tasks/`. It never writes to tracked files.
- **Draft PR and Jira** are shown as "not connected yet", never faked.

The theme is now light only, with tinted neutrals.
**Why:** a reviewer, or an engineer, should see one feature go from request to shipped tasks in the order the work happens, not five pages grouped by audience.
**Agreed by:** Dhrumil (design brief confirmed 6 Dec). Urja informed: M-20261206-dhrumil-2.
