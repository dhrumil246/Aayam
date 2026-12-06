# Twin experiment with real solvers

Each solver saw one ticket (`instruction.md`) and the base repo only. Its patch was graded against its own task's feature tests and its twin's (`scripts/twin_solver_matrix.py`, Docker). Patches are in `report/twin_solver_patches/`.

**4 of 8 patches followed their ticket** (pass their own tests, fail the twin's). **0 passed both**, which would point at a test that misses the changed rule.

| Solver | Pair | Ticket | Own tests | Twin's tests | Verdict |
|---|---|---|---|---|---|
| gemini-3.5-flash-lite | conflict-exclusive-group | A | 2/4 | 2/5 | missed its own ticket |
| gemini-3.5-flash-lite | conflict-exclusive-group | B | 2/5 | 2/4 | missed its own ticket |
| gemini-3.5-flash-lite | conflict-xor-group | A | 2/4 | 2/4 | missed its own ticket |
| gemini-3.5-flash-lite | conflict-xor-group | B | pass | 2/4 | followed its ticket |
| gemini-3.5-flash-lite | repetition-count-cap | A | 4/5 | 2/4 | missed its own ticket |
| gemini-3.5-flash-lite | repetition-count-cap | B | pass | 2/5 | followed its ticket |
| gemini-3.5-flash-lite | validation-disallow-empty | A | pass | 4/6 | followed its ticket |
| gemini-3.5-flash-lite | validation-disallow-empty | B | pass | 5/8 | followed its ticket |

## Where the misses fail (checked 6 Dec)

All 4 patches that missed their own ticket fail **only tests of the changed rule** (the pivot requirement). They pass every shared-feature test:

| Pair | Ticket | Changed rule | Failing tests |
|---|---|---|---|
| conflict-exclusive-group | A | R4 | `test_new__R2_R3_R4__exclusive_options_raise_usage_error_when_provided_together`, `test_new__R4__pivot_probe` |
| conflict-exclusive-group | B | R4 | `test_new__R2_R4__…drops_subsequent_with_warning`, `test_new__R3_R4__…during_post_processing`, `test_new__R4__pivot_probe` |
| conflict-xor-group | A | R2 | `test_new__R2__multiple_xor_group_options_raise_usage_error`, `test_new__R2__pivot_probe` |
| repetition-count-cap | A | R2 | `test_new__R2__pivot_probe` |

None of the four meets the twin's tests either, so each implemented a third behaviour on the changed case rather than the twin's rule.

**What this shows:** the solver built the shared feature every time but got the one changed sentence wrong half the time, and the tests caught exactly that. We have not yet run the factory's diagnosis (search plus judge) on these four. That step would separate solver mistakes from tickets that leave the case open.

**Solvers we could not use:** Groq's free tier allows 8,000 tokens per minute, and every solver prompt is over 30,000 tokens, so `openai/gpt-oss-120b` produced no patch. A stronger paid solver (OpenRouter) was not run, to stay inside the shared $2 budget.
