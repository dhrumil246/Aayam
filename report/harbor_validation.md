# Harbor validation

Run on 5 Dec 2026 with Harbor 0.25.0 (`uv pip install harbor==0.25.0`) and Docker, on Windows 11.
The tasks in `tasks/` were generated from `packages/` by `python -m factory.harbor`.

**Result:** all 6 tasks pass the rules' check: `nop` scores 0.0 and `oracle` scores 1.0.
Harbor's verifier also agrees with the factory's own grading on 36 of the 37 wrong and
alternative patches the factory recorded. The one difference is explained below; on it,
Harbor is the stricter of the two.

Reward rule (`tests/grade.py`): 0 if any `pass_to_pass` test does not pass; otherwise the
share of `fail_to_pass` tests that pass. Skipped, xfailed and missing tests count as not passing.
Before grading, `tests/test.sh` restores click's `tests/` and `pyproject.toml` to the base
commit and deletes any `conftest.py` or pytest config the agent added.

## nop and oracle (the rules' validation)

`harbor run -p tasks/<task> -a nop|oracle -k 1 -o <out> --no-delete -y`, Harbor 0.25.0, Docker.

| Task | fail_to_pass | pass_to_pass | nop | oracle |
|---|---:|---:|---:|---:|
| click-conflict-exclusive-group-A | 3 | 2405 | 0.0 | 1.0 |
| click-conflict-exclusive-group-B | 4 | 2405 | 0.0 | 1.0 |
| click-conflict-xor-group-A | 3 | 2405 | 0.0 | 1.0 |
| click-conflict-xor-group-B | 3 | 2405 | 0.0 | 1.0 |
| click-repetition-count-cap-A | 4 | 2405 | 0.0 | 1.0 |
| click-repetition-count-cap-B | 3 | 2405 | 0.0 | 1.0 |
| click-validation-disallow-empty-A | 7 | 2405 | 0.0 | 1.0 |
| click-validation-disallow-empty-B | 5 | 2405 | 0.0 | 1.0 |

**Rerun on 6 Dec with the hardened verifier** (`python -P` plus the tamper check; see `report/reward_hacking.md`), on macOS with Harbor 0.25.0 and the same command: all 8 tasks again score `nop` 0.0 and `oracle` 1.0.

The two `validation-disallow-empty` rows were run by Dhrumil on macOS on 5 Dec, with Harbor 0.25.0 and the same command. That pair was generated after the ticket fix (7b4c0fd). Its recorded patches have not been through the cross-check below yet.

## Every recorded patch through Harbor's verifier

Each mutant, held-out and solver patch was put in `solution/` and run with `-a oracle`. "Factory" is what the factory's own grading recorded for that patch.

| Task | Patch | Kind | Factory verdict | Factory: all feature tests pass | Harbor reward | Agree |
|---|---|---|---|---|---:|---|
| click-conflict-exclusive-group-A | gemini-3-5-flash-lite_A | solver | - | no | 0.33 | yes |
| click-conflict-exclusive-group-A | mutant_A_R1 | mutants | - | no | 0.00 | yes |
| click-conflict-exclusive-group-A | mutant_A_R2 | mutants | - | no | 0.33 | yes |
| click-conflict-exclusive-group-A | mutant_A_R3 | mutants | - | no | 0.33 | yes |
| click-conflict-exclusive-group-A | mutant_A_R4 | mutants | - | no | 0.33 | yes |
| click-conflict-exclusive-group-A | valid_alt_A | heldout | valid_alt_actually_wrong | no | 0.33 | yes |
| click-conflict-exclusive-group-A | wrong_1 | heldout | heldout_wrong | no | 0.33 | yes |
| click-conflict-exclusive-group-A | wrong_3 | heldout | heldout_wrong | no | 0.33 | yes |
| click-conflict-exclusive-group-B | gemini-3-5-flash-lite_B | solver | - | no | 0.25 | yes |
| click-conflict-exclusive-group-B | mutant_B_R1 | mutants | - | no | 0.25 | yes |
| click-conflict-exclusive-group-B | mutant_B_R2 | mutants | - | no | 0.25 | yes |
| click-conflict-exclusive-group-B | mutant_B_R3 | mutants | equivalent | yes | 1.00 | yes |
| click-conflict-exclusive-group-B | mutant_B_R4 | mutants | - | no | 0.25 | yes |
| click-conflict-exclusive-group-B | valid_alt_B | heldout | valid_alt_actually_wrong | no | 0.25 | yes |
| click-conflict-exclusive-group-B | wrong_1 | heldout | heldout_wrong | no | 0.00 | yes |
| click-conflict-exclusive-group-B | wrong_2 | heldout | heldout_wrong | no | 0.25 | yes |
| click-conflict-exclusive-group-B | wrong_3 | heldout | heldout_wrong | no | 0.00 | yes |
| click-conflict-xor-group-A | mutant_A_R1 | mutants | equivalent | yes | 1.00 | yes |
| click-conflict-xor-group-A | mutant_A_R2 | mutants | - | no | 0.33 | yes |
| click-conflict-xor-group-A | valid_alt_A | heldout | valid_alt | yes | 1.00 | yes |
| click-conflict-xor-group-A | wrong_1 | heldout | heldout_wrong | no | 0.33 | yes |
| click-conflict-xor-group-A | wrong_2 | heldout | heldout_wrong | no | 0.33 | yes |
| click-conflict-xor-group-B | mutant_B_R1 | mutants | - | no | 0.33 | yes |
| click-conflict-xor-group-B | mutant_B_R2 | mutants | - | no | 0.33 | yes |
| click-conflict-xor-group-B | valid_alt_B | heldout | valid_alt | yes | 1.00 | yes |
| click-conflict-xor-group-B | wrong_1 | heldout | heldout_wrong | no | 0.00 | yes |
| click-conflict-xor-group-B | wrong_2 | heldout | heldout_wrong | no | 0.33 | yes |
| click-repetition-count-cap-A | mutant_A_R1 | mutants | - | no | 0.25 | yes |
| click-repetition-count-cap-A | mutant_A_R2 | mutants | - | no | 0.25 | yes |
| click-repetition-count-cap-A | valid_alt_A | heldout | did_not_apply | no | 0.00 | yes |
| click-repetition-count-cap-A | wrong_1 | heldout | heldout_wrong | no | 0.00 | yes |
| click-repetition-count-cap-A | wrong_2 | heldout | heldout_actually_valid | yes | 0.00 | **no** |
| click-repetition-count-cap-B | mutant_B_R1 | mutants | - | no | 0.33 | yes |
| click-repetition-count-cap-B | mutant_B_R2 | mutants | - | no | 0.33 | yes |
| click-repetition-count-cap-B | valid_alt_B | heldout | valid_alt_actually_wrong | no | 0.00 | yes |
| click-repetition-count-cap-B | wrong_1 | heldout | heldout_wrong | no | 0.00 | yes |
| click-repetition-count-cap-B | wrong_2 | heldout | heldout_wrong | no | 0.00 | yes |

Agreement: 36/37.

How to read the second table: "Factory: all feature tests pass" is the factory's recorded grade
for that patch (`packages/*/evaluator/evidence/`). "Agree" means Harbor's reward is 1.0 exactly
when the factory saw every feature test pass.

- **Equivalent mutants score 1.0** (exclusive-group-B `mutant_B_R3`, xor-group-A `mutant_A_R1`).
  G6 already found no input within the contract that tells them apart from the reference, so
  they are correct implementations, not grader holes.
- **The accepted valid alternatives score 1.0** (xor-group A and B): a different but correct
  implementation is not penalised.
- **The one disagreement:** repetition-count-cap-A `wrong_2` passes all 4 feature tests,
  and the G6h judge ruled its behaviour allowed by the ticket (`heldout_actually_valid`). But
  it also changes `Option.to_info_dict()` and breaks 6 of click's existing
  `tests/test_info_dict.py` tests. G6h grades held-out patches with the feature tests only;
  Harbor also runs the regression suite, so it correctly scores the patch 0.0. Neither
  verdict counts the patch as a wrong patch the grader accepted.
- `valid_alt_A` in repetition-count-cap-A does not apply to the pinned repo, so it scores 0.0,
  as recorded in G6h.

Reproduce one task (Docker running, about 3 minutes):

```
harbor run -p tasks/click-conflict-xor-group-A -a nop    -k 1 -o jobs --no-delete -y   # 0.0
harbor run -p tasks/click-conflict-xor-group-A -a oracle -k 1 -o jobs --no-delete -y   # 1.0
```

The second table was produced with `scripts/harbor/harbor_crosscheck.py` (builds one task copy per
recorded patch) and `scripts/harbor/harbor_summary.py` (this table), then
`harbor run -p <copies dir> -a oracle -k 1 -n 3 -o <out> --no-delete -y`.
