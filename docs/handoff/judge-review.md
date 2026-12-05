> Handoff material from Heet, 5 Dec 2026: a read-only "skeptical judge" review of the repo, written by a Claude Code subagent against the official rules.
> Item 1 (Harbor export plus nop/oracle) is now done on `heet/harbor`; see `report/harbor_validation.md`. Everything else below is still open. The task list is in `outbox/to-dhrumil.md` M-20261205-heet-8.

## Skeptical-judge review: Aayam "Twin-Ticket Task Factory" (read-only; nothing was edited or committed, `.env` not read)

### Verdict
The engineering is strong: a pinned image digest, a hash-locked environment, a resumable pipeline, offline replay checked on Windows and macOS (`report/replay_check.txt`), and 262 fast tests. The twin-ticket idea is original. But **the submission currently misses two hard requirements**:
- **Packages are not in Harbor format.** No `instruction.md`, `task.toml`, `solution/`, `tests/fail_to_pass.json` or `tests/pass_to_pass.json`, and `harbor run` has never been executed (`outbox/to-dhrumil.md` M-20261205-heet-6).
- **There are only 2 distinct features across 6 packages.** The rule asks for 5.

Those two gaps would cap the score whatever else is polished.

---

## 1. Score estimates (as of now → if the top items below are done)

**(1) Implementation & Repeatability: 4/10 → 7–8**
- Judges' standardized harness can't run the packages. `packages/*/env/Dockerfile` does `COPY click /work/click` from a build context only `factory/adapter_click.py` creates, and `evaluator/replay.sh` needs the whole factory repo.
- Full generation needs three providers' keys (Gemini, Groq, OpenRouter: `.env.example`). `runs/` (including the 2.1 MB `llm_cache`) is gitignored, so judges cannot reproduce generation offline. The pipeline accepted 3 of about 44 attempts (~7%).
- In its favour: digest-pinned base image, `--require-hashes` lock, network-off sandbox, CI, and offline replay matched on 2 operating systems. That is real repeatability work; it just isn't in the form judges will run.

**(2) Validity & Validation Evidence: 5/10 → 7**
- No nop = 0.0 / oracle = 1.0 evidence. G1–G3 approximate it but are not the required matrix.
- The headline "3 → 0 wrong patches" (website, `docs/m1.md`) comes from the **hand-made golden pair**. On all 3 generated pairs, G6h measured 0 accepted by the initial grader and 0 by the final one, so the hardening effect on factory output is unshown. A valid alternative passed on only 2 of 6 packages (xor-group). The rest were excused as "actually wrong" or "did not apply" after the G6h rule was relaxed on 5 Dec and only G6h was re-run (`outbox/to-heet.md` M-20261205-dhrumil-1).
- The graders are thin: 3–4 fail-to-pass tests each, mostly the same single invocation. Mutants that should die survive in principle (section 2). In `click-conflict-exclusive-group-B/evaluator/tests/test_feature.py`, LLM reasoning was left in the test ("Wait, the failure in R3/R4 test was: … got 'foo=False bar=True baz=True'"). That shows the test was tuned against observed reference output, which contradicts the "graders written from the ticket only" claim.

**(3) Task Quality & Novelty: 4/10 → 6–7**
- **Variation:** exclusive-group, xor-group and the golden `conflicts_with` are one feature (mutually exclusive options) with three API spellings. The only other feature is max_count. The design itself counts a twin pair as one feature (`docs/design.md` §19).
- **Systemic ticket defects:**
  - The Background contradicts side B's pivot.
  - "Policy A" / "Policy B" leak into requirement text.
  - Titles are broken ("# A new `xor_group` parameter on `click").
  - Several requirements are implementation jargon ("marked as conflicting", "during post-processing").
- **Novelty of the method is genuinely good:** twins, pivot probe, ticket-derived expectations, cross-grading.

---

## 2. Ticket-by-ticket critique

All tests use only the public API through `CliRunner` and an exec'd `DEMO_APP`, which is good. The problems are clarity and test strength.

**conflict-exclusive-group-A** (`packages/click-conflict-exclusive-group-A/task.md`)
- **Realism:** high. Mutually exclusive options are a long-standing request to click, usually met by third-party libraries. The flip side is contamination: models have seen it many times.
- **Clarity:**
  - R4 says "Policy A raises…". The solver has no idea what Policy A is.
  - "list of other option names" doesn't say whether that means parameter names (`'bar'`) or flags (`'--bar'`). The demo uses `'bar'`, so a flag-only implementation fails every behaviour test. The golden ticket said "names or flags"; this one doesn't.
  - "exclusive set" suggests `--bar --baz` should also conflict, but the reference doesn't do that (tests avoid it, so it's unfair only to the reader).
  - R2 and R3 aren't observable behaviour.
- **Tests:**
  - `test_new__R2_R3_R4…` and `test_new__R4__pivot_probe` are the same invocation (`--foo --bar`).
  - No test that `--foo` alone still works. A patch that errors whenever `--foo` is passed (naming its exclusive list) passes everything.
  - The R1 test only checks the constructor, so a stub that only adds the keyword argument scores 1/3.

**conflict-exclusive-group-B**
- **Clarity:**
  - Background says the feature "raises a UsageError", which contradicts R4.
  - R4 says "silently drops … logging a warning", which contradicts itself.
- **Tests:**
  - `'warning' in output.lower()` checks a word the ticket never requires. A solver printing "Ignoring --bar (conflicts with --foo)" fails, so this is a wide test.
  - All three behaviour tests use `--foo --bar`. The defining part of policy B (first one wins) is never tested in the reverse order `--bar --foo`.
  - The leftover LLM reasoning comment noted above.

**conflict-xor-group-A**
- **Clarity:**
  - The title is cut at "click." by `_title_from_feature` (`factory/propose/ticket.py:8`, `split(".")`).
  - "Immediately aborts parsing" isn't observable.
  - Otherwise it's clear, and the group id avoids the name-versus-flag ambiguity.
- **Tests:**
  - The R2 test uses `'--foo' in out or '--bar' in out`, which is weaker than the ticket; the pivot probe does check both.
  - No test that a single grouped option works, or that options in different groups don't conflict. "Error whenever any xor_group option is given" survives.
  - Mutant R1 was logged as equivalent.
- **Duplicate:** this is functionally the same as exclusive-group-A and golden A: error naming both options.

**conflict-xor-group-B**
- **Clarity:**
  - Background: "raising a usage error if more than one is supplied". That is a direct contradiction of R2 (rightmost wins silently).
  - "Left to you: Exact formatting string of the usage error", but this ticket has no usage error.
- **Tests:** fair and the best of the six. Both orders are tested, and treating a discarded flag as False is a reasonable reading.
- **Duplicate:** this is **the golden B policy (last wins) with a renamed API**.

**repetition-count-cap-A**
- **Realism:** moderate and plausible (argument-cardinality limits). It is a genuinely different family.
- **Clarity:**
  - It doesn't say whether exactly `max_count` occurrences is allowed. "Exceeds" implies yes, but nothing tests it.
  - It doesn't say whether env or default values count.
- **Tests:**
  - No boundary test (`-v -v` with max 2 must pass), so an off-by-one `>=` mutant survives.
  - `'too many' in output` pins exact wording the ticket doesn't fix.
  - `assert opt.max_count == 3` checks an attribute the ticket never promises.

**repetition-count-cap-B**
- **Clarity:**
  - Background says "raising a UsageError if the user exceeds…", which contradicts R2.
  - "Custom exit codes for max_count violations" is left open even though B has no violation.
  - Capping for `multiple=True` (keep first N or last N?) is unspecified. Fairly, it's also untested.
- **Tests:**
  - `-v×3` and `-v×4` are tested, but not below the cap. "Always set the value to max_count" passes everything.
  - The same `opt.max_count` attribute assumption as A.

**Near-duplicates, bluntly:**
- exclusive-group-A, xor-group-A and golden-A are the same task three times.
- golden-B and xor-group-B are the same policy.
- exclusive-group-B (first wins plus a warning) is the only different conflict policy.
- A judge applying "rewording is not variation" will count **one conflict feature + one repetition feature = 2**.
- G8 (novelty) only checks against upstream click, not against pairs the factory already accepted. That is why xor-group got through.

**Root cause of the ticket defects (fix this in the pipeline, not by hand):** `render_ticket` puts `seed.feature` into both tickets as Background, and the seed prompt writes the feature text with policy A's rule in it. The contract prompt also lets the model write "Policy A/B" into requirement text.

---

## 3. Top 10 improvements (ranked by score impact ÷ effort)

**Split the work across the team.** One person on #1. Two or three run #2 → #3 on their own machines with their own free Gemini keys. Everyone converges on #7–#9 in the last 6 hours. **Stop generation at T-8h no matter what.**

**Strategy: distinct families vs polishing.** Distinct families win, because 5 distinct tasks is a hard requirement. But first do the 1-hour renderer fix (#2), so every new ticket comes out clean. Never hand-polish outputs: every fix should be a pipeline change plus a re-render or re-run, logged as such. "Automated pipeline reliability takes precedence over manual output corrections."

**1. Harbor 0.25 export, plus nop/oracle runs on every task.** About 5h. Moves (1) and (2); this is the gatekeeper.
- `pip install "harbor==0.25.*"`. Scaffold one task and check the exact layout and reward path against Harbor's docs; I believe the verifier writes `/logs/verifier/reward.txt`, but verify it.
- Add `export_harbor()` to `factory/export.py`, writing:
  - `instruction.md` (rendered ticket);
  - `task.toml` (repo `https://github.com/pallets/click`, `base_commit = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"`, tag 8.5.1, license BSD-3-Clause for click plus your own license for the generated content, timeouts);
  - `environment/Dockerfile` that builds standalone: same pinned digest, `git clone` click and check out the SHA (or ship a vendored tarball), hashed lock, editable install;
  - `solution/solve.sh` applying `solution.patch`;
  - `tests/test.sh` with the feature test file, `fail_to_pass.json` and `pass_to_pass.json`.
- **Gotchas:**
  - Put `test_preserved__*` in **pass_to_pass**, not fail_to_pass. Those tests pass on base, so in fail_to_pass they would make nop score 0.25–0.33 instead of 0.0.
  - Exclude the `less`-dependent pager tests from pass_to_pass (`evaluator/regression.txt`). Otherwise oracle fails in a container without `less`.
  - Reward = 0 if any pass_to_pass test fails, else the share of fail_to_pass tests that pass.
- Run `harbor run -p <task> -a nop` and `-a oracle` for all 6 tasks plus new ones. Commit the logs and a results table (e.g. `report/harbor_validation.md`). Keep the current `evaluator/` evidence alongside.

**2. Fix ticket rendering and add a ticket lint.** About 1h. Moves (3); do it before generating more.
- Title: split on `r"\.\s"`, not on `"."`.
- Build Background from the stakeholder reason plus the shared (non-pivot) requirements only. Drop `seed.feature`, or make the seed prompt describe the feature without either policy.
- A lint gate that rejects or retries tickets with `/\bpolicy [AB]\b/i`, unbalanced backticks, or "Left to you" items about an error that only the other side raises.
- Re-render the 6 existing tickets from their frozen contracts. Tests don't change, so validity holds.

**3. Generate at least 3 more pairs from new families** (precedence, validation, lifecycle/retry/deprecation; no more conflict or repetition). About 3 person-hours plus 8–14 machine-hours spread over machines. Moves (3), the hard requirement, and (1), since it demonstrates repeatability.
- First, cheap yield fixes for the "contracts" rejections, which were 5 of the rejections in Heet's 20 runs (`report/index.html`): copy A's `demo_app` to B deterministically; add probe tokens to `grammar` automatically.
- Resume the drafts with `--reopen`: `precedence-default-fallback-scope`, `repetition-accumulate-strategy`.
- G9 rejected 5 pairs at mean 3.67 against a 4.0 threshold (`factory/propose/realism.py:27`). Don't lower it silently. Add decision D-6: scores from 3.5 to 4.0 go to logged human sign-off, as design §8 already allows.
- Budget: about $1.83 of the $2 left, roughly $0.01–0.05 per pair. The limit is Gemini's 500 requests a day per key, so use several keys.

**4. Declare all models and tools, and log manual interventions.** About 1.5h. Moves (1), (2) and (3); it also removes a disqualification risk.
- A `docs/technical.md` covering:
  - design decisions, assumptions and variation strategy;
  - every model: Gemini 3.5 Flash-Lite, Groq gpt-oss-120b, Claude Haiku 5.5 through OpenRouter, DeepSeek v4.1 Flash (sensitivity runs);
  - every AI coding assistant used to build it (the repo has `.claude/`, `.codex/`, `.agents/`, `.github/agents/`);
  - tools: three.js and Google Fonts on the site, Hypothesis, Streamlit;
  - a **manual-fixes log**: the golden pair is hand-made; the G6h rule was relaxed on 5 Dec and only G6h re-run, which flipped `conflict-exclusive-group` and `repetition-count-cap` to accepted; G9 sign-offs.
- Fix README: it claims "the Anthropic Python SDK", but `factory/llm.py` uses stdlib `urllib`. Move "Team: start here" out of the submission README.
- Add a `LICENSE`. There is none at the repo root.

**5. Grader hygiene as an automated export step.** About 1h. Moves (2).
- Strip comments from LLM-written graders.
- Remove duplicate invocations, so `--foo --bar` doesn't carry 3 of the 4 tests' weight.
- Lint asserts on output substrings that the ticket leaves open (`'warn'`, and `'too many'` arguably) and on attributes the ticket doesn't promise (`opt.max_count`). Either relax the test or put the attribute in the ticket's Public API.

**6. Negative-space and boundary tests, plus measured mutation testing.** About 3h. Moves (2) strongly.
- Contract prompt: require the clauses golden had as R2/R3: "one option alone behaves as before", "unrelated options unaffected", and a value at the limit is accepted.
- Mutant prompt: require these classes: always-trigger, never-trigger, off-by-one, constant-output.
- Add a small deterministic operator mutator over the reference patch's added lines (flip comparisons, negate conditions, drop `raise`). Report a kill rate per package. This is the mutation testing the judges recommend; mutmut was never run.
- Concrete survivors today:
  - exclusive-A and xor-A: "error whenever a grouped option is given";
  - rep-A: off-by-one (`>=`);
  - rep-B: "always set the value to max_count";
  - kwarg-only stub patches score 25–33%.
- If there's no time to repair the graders, report the survivors honestly as known gaps. That still earns credit.

**7. Rebuild the report and website from all runs, and label honestly.** About 1.5h. Moves (2) and the presentation.
- `report/index.html` still says "1/20 accepted" and "valid alternatives accepted: none yet". Rebuild from both `runs/` folders (M-20261205-dhrumil-2).
- The website's hero numbers ("3 → 0", "2 of 2 models missed the rule") come from the golden hand-made pair.
  - Label them "hand-built calibration pair".
  - Add the generated pairs' figures.
  - Fix the package names: `click-conflict-format-flags-A/B` don't exist in `packages/`.
  - Commit `runs/sensitivity_*.json` somewhere tracked: `runs/` is gitignored, so the claim can't be inspected.
  - In the DeepSeek run, ticket A crashed with `UnboundLocalError` rather than "missing the rule". Say so.

**8. One-command judge path.** About 2h. Moves (1).
- A `scripts/judge.sh` that runs: fast tests → offline replay of all packages → Harbor nop and oracle on all tasks → a summary table.
- A factory Dockerfile (with the Docker CLI, mounting `docker.sock`) so it runs in a standard container.
- Commit the LLM cache for accepted pairs (2.1 MB, after a secret scan), so `FACTORY_OFFLINE=1 python -m factory generate --pair-id X` reproduces **generation**, not just replay, with no keys. That is a big repeatability point.
- Document a single-provider setup that needs one key.

**9. Walkthrough video (mandatory).** About 3h including retakes. Storyboard, 3–5 minutes, in this order:

| Time | What to show |
|---|---|
| 0:00–0:20 | Problem and one-line pitch: pinned click becomes Harbor tasks, and twins prove the tests check the requirement. |
| 0:20–0:55 | A clean clone, then `factory generate --family <new family> --pair-id X`. Speed up live, or run `FACTORY_OFFLINE=1` from the cache. Show stages ticking through G8/G9 → contracts → references → graders → G1–G7, and the cost line. |
| 0:55–1:25 | Ticket A and ticket B side by side (Streamlit tab 1), with the one differing sentence highlighted. |
| 1:25–2:15 | **The required matrix:** `harbor run -a nop` → 0.0 and `-a oracle` → 1.0 for **every** task, as a terminal table. Then open one package tree: `task.toml` with `base_commit`, `instruction.md`, `tests/fail_to_pass.json`. |
| 2:15–2:55 | Pivot probe through both real patches, the cross-grade matrix, the mutant kill table, held-out wrong patches rejected. Show M1 before/after, labelled as the calibration pair. |
| 2:55–3:30 | Break-the-grader live: type an invocation, then "Find a small difference", then the exported pytest file. |
| 3:30–4:00 | Variation: the family grid with at least 5 families, and two tickets from different families. Mention that the dedupe gate excluded xor-group. |
| 4:00–4:30 | Offline replay with no keys (`"matches": true`), checked on Windows and macOS. |
| 4:30–5:00 | Funnel with rejection reasons, failure cases, models and tools declared, limitations. |

**10. Cross-pair semantic dedupe gate (G8b).** About 1h. Moves (3).
- Compare each new seed's API and policy against already-accepted seeds, using an LLM judge or API/keyword overlap, plus a per-family quota.
- Run it retroactively: it should flag xor-group as a duplicate of exclusive-group.
- Present this openly: "the gate caught our own duplicate; xor-group is kept as a calibration pair and not counted toward the 5." Judges reward honest self-correction.

**Wow features** (per your hackathon rule). The finals on Dec 20 give two extra weeks, so **don't spend submission-day time on these**; protect one slot for after submission:
- **(a) Live twin leaderboard through Harbor.** Run 3–4 solver agents blind on every twin task and show the A/B diagonal: "models pass the shared requirements and miss the one changed sentence." About 4–6h plus API cost. Memorable on stage, and it reuses Harbor runs you'll already have.
- **(b) A second repo adapter on stage** (e.g. zod) to prove carry-over. 1–2 days.

Recommend (a) for Dec 20. Neither should displace #1–#9 tomorrow.

---

## 4. Disqualification and heavy-penalty risks (ranked)

1. **Non-Harbor packages.** "Strictly adhere to Harbor 0.25.x". Judges can't run nop/oracle, so the validation matrix is unverified. Near-certain heavy penalty. Fix with #1.
2. **Fewer than 5 distinct tasks.** Only 2 features. xor-group is a re-skin of exclusive-group, and the twins are a deliberate one-rule variation that judges may not count. Fix with #3 and #10.
3. **Undeclared models or tools.** Four LLMs, AI coding assistants and the website libraries are missing from README, which lists only the Anthropic SDK. Fix with #4.
4. **Undocumented manual interventions or apparent goal-post moving.**
   - The golden pair is hand-made, yet the site says "Every figure comes from a real run".
   - The G6h rule was changed after the fact and only G6h re-run, flipping 2 pairs to accepted.
   - LLM repair comments in a grader show it was tuned to reference output.
   - All of these are disclosed only in `outbox/`, not in the submission docs. Fix with #4, #5 and #7.
5. **No walkthrough video.** It's a required deliverable, and design §12 also calls it mandatory. Fix with #9.
6. **Licensing.** No `LICENSE` file and no license in any task. The packages contain click-derived patches (BSD-3-Clause attribution needed). Fix with #1 and #4.
7. **Repo hygiene at tag time.** `animated_humanoid_robot.zip`, `.claude/`, `.codex/`, `.agents/`, `.github/{agents,hooks,skills}/` and `skills-lock.json` are untracked, and `demo/web/refresh_data.py` has an uncommitted change. Don't `git add -A` before tagging `v1.0-submission`. Confirm `.env` is not tracked (it is gitignored) and that `github.com/dhrumil246/Aayam` is accessible to judges.
8. **Test-integrity weak spots** a mutation-minded judge will find: survivable mutants, stub partial credit, wording-substring asserts (sections 2 and 3, #5 and #6). These are penalties, not disqualification.

**Files cited:** `README.md`, `docs/design.md`, `docs/m1.md`, `outbox/decisions.md`, `outbox/to-dhrumil.md`, `outbox/to-heet.md`, `factory/propose/ticket.py`, `factory/propose/realism.py`, `prompts/propose/contract.md`, `packages/*/task.md`, `packages/*/evaluator/{solution.patch,tests/test_feature.py,meta.json,regression.txt,replay.sh}`, `packages/*/env/Dockerfile`, `fixtures/golden/ticket_{A,B}.md`, `report/index.html`, `report/replay_check.txt`, `demo/web/index.html`, `demo/app.py`, `demo/script.md`, `.gitignore`, `pyproject.toml`. All are under `C:\Users\heet1\Desktop\Coding\InnoData\`.
