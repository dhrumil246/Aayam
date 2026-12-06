# Demo video: script and recording plan

Target length: 4 minutes. One take per section, cut together. Narration is written to be read aloud at about 150 words a minute.

## Before recording

- Start the app: `python -m factory ui` (offline replay, no keys). Browser at 1600 x 1000, zoom 100%, light theme.
- Terminal beside it, font 16 pt, in the repo root, history cleared.
- Have `twin-ticket-factory.pptx` open on slide 3 for the opening explanation.
- Screen recorder: QuickTime (File > New Screen Recording) or OBS, 1080p, microphone on, notifications off (Focus mode).
- Pre-run once so Docker images are cached: `harbor run -p tasks/click-conflict-xor-group-A -a oracle -k 1 -o /tmp/h --no-delete -y`.

## 0:00 to 0:30 · The problem (slide 2, then slide 3)

> Coding agents are judged on generated tasks. But if a ticket has one unusual rule, an agent can skip it and still pass tests that only check the common path. So the benchmark can't tell "built the feature" from "followed the specification".
>
> Our factory makes every task as a twin: two tickets for the same click feature that differ in exactly one rule. A correct solution for ticket A must fail B's tests on that rule, and the other way round.

## 0:30 to 1:15 · Request and tickets (app: Factory page)

Click `conflict-xor-group` in the rail. Show the Request step, then click **Tickets**.

> This is one accepted pair. The request: a new `xor_group` parameter on `click.Option`. Here are the two tickets side by side. Everything is shared except the highlighted lines: ticket A raises an error when two options from the group are given; ticket B keeps the first and warns. Each change has a stakeholder reason, written into the ticket.

## 1:15 to 1:50 · Generate (app: Generate step)

Click **Generate**. Let the replay run through the stepper.

> Twelve stages turn a request into a pair. Models propose the feature, write contracts, tickets, reference solutions and hidden tests. Ordinary code runs every gate in Docker, and any gate can reject the pair. This is an offline replay from the cache; with `--live` it runs for real.

Click a rejected run in the rail (`conflict-mutual-exclusive-precedence`).

> Most attempts end here. 46 of 54 were rejected, each with its reason kept.

## 1:50 to 2:40 · Evidence (app: Evidence step)

Back to `conflict-xor-group`, click **Evidence**.

> Each gate in one sentence: the tests fail before the change and pass after, they are stable, they use only the public API, the twins separate, mutants are caught, and wrong fixes written before any solution existed are rejected.

Cut to slide 8 (real solver).

> We also gave each ticket to a blind solver model. It built the shared feature every time. In four of eight, it got the one changed sentence wrong, and those four fail exactly the tests for that rule. That is the experiment the twins exist for.

## 2:40 to 3:20 · Ship and Harbor (app: Ship step, then terminal)

Click **Ship**, then **Rebuild and compare**.

> Each ticket ships as a standalone Harbor task. Rebuilding from the saved package gives byte-identical files.

Terminal:

```bash
harbor run -p tasks/click-conflict-xor-group-A -a oracle -k 1 -o /tmp/h --no-delete -y
```

> In real Harbor every task scores 0 untouched and 1 with the reference. Give a task its twin's correct solution and it scores between 0.25 and 0.6.

## 3:20 to 3:50 · We attacked our own grader (slide 9)

> We wrote six cheating patches. Two got a perfect score: one replaced our grading plugin, one rewrote pytest results from inside click. We closed both and re-ran everything. A fresh clone reproduces all of it in fifteen minutes, and the whole project cost sixty-four cents in model calls.

## 3:50 to 4:00 · Close (slide 13)

> Tasks that measure whether an agent read the requirement. Everything shown is in the repository and reproducible. Thank you.

## After recording

- Trim dead air; keep the Generate replay at real speed (it is the "it's alive" moment).
- Add captions (QuickTime has none; use the YouTube auto-captions or iMovie titles for the key numbers).
- Export 1080p MP4, under the submission's size limit; check audio levels once on headphones.
