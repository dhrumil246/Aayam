# Demo script (about 6 minutes)

Follows design §12. Start with `sh demo/run_demo.sh` (Docker running, no API key needed). Warm the Docker
image once before going on stage by pressing **Reveal** on screen 3. The first container start takes a few
seconds; later ones are faster.

| # | Screen | Say | Do |
|---|---|---|---|
| 1 | Tickets | "We turn a real repository into new, runnable coding tasks. Here are two tickets for pinned click 8.5.1. They share a feature and differ in one rule." | Point at the highlighted sentences only. |
| 2 | Validation | "Existing tests pass on base, the feature tests fail on base, and each reference passes both." | Show the gate table; optionally **Replay** a package to show it reproduces with no model calls. |
| 3 | Pivot probe | "Read the changed sentence and predict what each version does for `--json --yaml`." | Let the audience pick, then **Reveal**: A exits 2 naming both options, B lets the last one win. |
| 4 | M1 | "A weak grader accepted a wrong patch. The factory found the case it missed, and the improved grader rejects it while a different valid solution still passes." | Show the before → after counts. |
| 5 | Break the grader | "Your turn: type any invocation." | Take a suggestion (for example `--yaml --verbose --json`), **Run both**, then **Find a small difference**, show the pytest file and **Run this test against both references**. |
| 6 | Diagnosis | "The blind solver never saw the reference. When it fails, a judge that sees only the ticket decides whether it's the solver, the grader or the ticket." | Open one example per verdict, then the numbers. |

Close: a second family (screen 1 with another pair) and the limitations from design §17, stated plainly.

**Backup video:** record one full run of this script (screen + voice) after the second rehearsal, and keep it with
the submission.
