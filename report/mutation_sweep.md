# Mutation sweep

Deterministic AST mutants of each reference solution's added lines, graded by the task's feature tests in Docker (`scripts/mutation_sweep.py`, no model calls). This is on top of gate G6, whose mutants are written by a model per requirement.

**Total: 85 of 105 mutants killed (81.0%).** Survivors are listed; some are equivalent (the same behaviour on every input), which no test can catch.

| Task | Candidates | Graded | Killed | Score |
|---|---:|---:|---:|---:|
| click-conflict-exclusive-group-A | 17 | 17 | 12 | 71% |
| click-conflict-exclusive-group-B | 24 | 24 | 20 | 83% |
| click-conflict-xor-group-A | 10 | 10 | 9 | 90% |
| click-conflict-xor-group-B | 11 | 11 | 10 | 91% |
| click-repetition-count-cap-A | 21 | 21 | 16 | 76% |
| click-repetition-count-cap-B | 9 | 9 | 6 | 67% |
| click-validation-disallow-empty-A | 7 | 7 | 6 | 86% |
| click-validation-disallow-empty-B | 6 | 6 | 6 | 100% |

## Surviving mutants

- **click-conflict-exclusive-group-A**: `src/click/core.py:1392 drop not`; `src/click/core.py:1383 and <-> or`; `src/click/core.py:1396 and <-> or`; `src/click/core.py:1389 In -> NotIn`; `src/click/core.py:1398 and <-> or`
- **click-conflict-exclusive-group-B**: `src/click/core.py:2209 and <-> or`; `src/click/core.py:2210 return None`; `src/click/core.py:2210 False -> True`; `src/click/core.py:2233 and <-> or`
- **click-conflict-xor-group-A**: `src/click/core.py:2215 and <-> or`
- **click-conflict-xor-group-B**: `src/click/core.py:2224 and <-> or`
- **click-repetition-count-cap-A**: `src/click/core.py:3205 raise -> pass`; `src/click/core.py:3207 raise -> pass`; `src/click/core.py:3206 1 -> 2`; `src/click/core.py:3657 0 -> 1`; `src/click/core.py:3661 0 -> 1`
- **click-repetition-count-cap-B**: `src/click/core.py:3693 and <-> or`; `src/click/core.py:3695 negate if`; `src/click/core.py:3695 and <-> or`
- **click-validation-disallow-empty-A**: `src/click/core.py:2675 and <-> or`
- **click-validation-disallow-empty-B**: none

## What the survivors mean (checked by hand, 6 Dec)

- **A real gap in the tests:**
  - `click-conflict-exclusive-group-A`, `core.py:1389 In -> NotIn`. The mutant treats any option whose names are not all in the exclusive list as conflicting, so an unrelated option used alongside an exclusive one would wrongly raise. R2 limits conflicts to "other options in the set", but no test passes an unrelated option alongside an exclusive one.
  - This is recorded as a known issue. The shipped task is unchanged, since a rejection is final (D-6).
- **Behaviour the ticket doesn't ask for:**
  - `click-repetition-count-cap-A`, `core.py:3205/3207 raise -> pass`, `3206 1 -> 2`. These are the reference's own checks that `max_count` is used with `count` or `multiple` and is at least 1.
  - The ticket never states either rule, so a test for them would reject solutions the ticket allows. Leaving them untested is correct.
- **Also a likely gap:**
  - `click-conflict-exclusive-group-A`, `core.py:1383 and <-> or`. The mutant counts options that did not come from the command line, such as a default value. R2 says only "receives a value from the command line", but no test sets a default on an exclusive option.
- **Not yet classified:**
  - the other `and <-> or` survivors: `exclusive-group-A:1396/1398`, `exclusive-group-B:2209/2233`, `xor-group-A:2215`, `xor-group-B:2224`, `count-cap-B:3693/3695`;
  - `exclusive-group-A:1392 drop not`;
  - `exclusive-group-B:2210`;
  - `count-cap-A:3657/3661 0 -> 1`.
  - Some may be equivalent; we have not checked each one.
