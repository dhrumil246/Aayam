# Golden held-out patches (conflict-format-flags)

Written by Heet from `ticket_A.md`, `ticket_B.md` and the click 8.5.1 source only, before any
reference patch or grader for this pair was opened (AGENTS.md Rule 2). They are measurement
for G6h and never feed `repair_grader`.

All five add `conflicts_with` to `click.Option` (so `click.option` accepts it too). Entries match
another option by parameter name, primary flag or secondary flag. Each patch implements the
behaviour at the **command** level, in `Command.parse_args`, using the parser's invocation order
(`param_order`) to tell which options were actually given on the command line. That is a
deliberately different place from the per-`Option` hook a reference would most likely use.

| Patch | Ticket | Expected verdict | What it does |
|---|---|---|---|
| `valid_alt_A.patch` | A | **correct** | After all values are processed, any two given options where either lists the other raise `UsageError` (exit 2): `'--json' cannot be used together with '--yaml'.` Both names come from `Parameter.get_error_hint`. |
| `wrong_A_1.patch` | A | wrong: **R4** | Order bug. Checks each declared pair once, and only when the first-declared option also came first on the command line. `--json --yaml` errors; `--yaml --json` silently lets the last one win. |
| `wrong_A_2.patch` | A | wrong: **R4** | Exits 2 on the conflict, but the message is `Conflicting options cannot be used together.` and names neither option. |
| `wrong_A_3.patch` | A | wrong: **R1** | Matches `conflicts_with` entries only against primary flags (`--yaml`). Parameter names (`conflicts_with=["yaml"]`) and secondary flags are silently ignored, so those conflicts are never detected. Identical to `valid_alt_A` on the golden demo app, which lists flags; only a test that names an option by its parameter name catches it. A plausible ship: the ticket's example and most docs use flags. |
| `valid_alt_B.patch` | B | **correct** | Before values are processed, every given option that conflicts with a later-given one is dropped from the parse (its value removed from `opts`, unless it shares the winner's slot), so it falls back to its default and the last one wins with no error. |

Notes:
- With the golden demo app, `--json` and `--yaml` share the destination `fmt`. Base click
  already lets the last of two shared-slot flags win, so on that app `valid_alt_B` matches base
  behaviour, and ticket B's new tests can only fail on base through the missing
  `conflicts_with` keyword (R1).
- `wrong_A_3` is the only patch whose defect is invisible through the golden `demo_app`. If the
  final grader accepts it, that is an honest G6h finding (no grader test names an option by its
  parameter name), not a grader bug in the strict sense of the contract.
