"""G6: requirement-targeted mutants and the kill check.

Owner: Urja. A mutant is a complete, plausible implementation (a diff
against the pinned base) that breaks exactly one requirement. Only a grader
test failing with an assertion or a missing API counts as a kill; a mutant
that doesn't apply or crashes everything is "invalid", not killed.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

from factory import adapter_click, sandbox
from factory.evaluate.solver import edits_from_reply, to_diff
from factory.llm import DEFAULT_MODEL, llm, load_prompt
from factory.schema import Contract, GateResult, Pair, Patch
from factory.validate import equivalence, search  # noqa: F401  (tests patch mutants.search.diff_search)

MAX_TRIES = 3  # first try + 2 retries
KILL_KINDS = ("assertion", "missing_api")


def _extract_diff(text: str) -> str | None:
    blocks = re.findall(r"```(?:diff|patch)?[ \t]*\n(.*?)```", text, re.S)
    for candidate in [*blocks, text]:
        candidate = candidate.strip("\n")
        if re.search(r"^--- ", candidate, re.M) and re.search(r"^\+\+\+ ", candidate, re.M) \
                and re.search(r"^@@ ", candidate, re.M):
            start = re.search(r"^(diff --git |--- )", candidate, re.M).start()
            return candidate[start:] + "\n"
    return None


def _sources(reference_diff: str) -> dict[str, str]:
    """Original source of every file the reference touches (search/replace edits are made against it)."""
    repo = adapter_click.repo_dir(adapter_click.PIN)
    paths = sorted({line[6:].strip() for line in reference_diff.splitlines() if line.startswith("+++ b/")})
    return {p: (repo / p).read_text(encoding="utf-8") for p in paths if (repo / p).is_file()}


def _reply_diff(text: str, sources: dict[str, str]) -> tuple[str | None, str]:
    """(diff, problem): edits JSON is built into a diff by difflib; a plain diff reply still works."""
    edits = edits_from_reply(text)
    if edits is None:
        diff = _extract_diff(text)
        return diff, "" if diff else "it had neither edits JSON nor a unified diff"
    try:
        return to_diff(sources, edits), ""
    except ValueError as e:
        return None, str(e)


def make_mutants(contract: Contract, ticket: str, reference: Patch, out_dir: Path) -> list[Patch]:
    """Write one plausible wrong patch per requirement into `out_dir`.

    A requirement whose mutant still isn't a usable diff after the retries is
    skipped; G7 then reports that requirement as having no killed mutant.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ref_text = Path(reference.path).read_text()
    model = os.environ.get("FACTORY_MODEL_DEFAULT", DEFAULT_MODEL)
    others = {r.id: r.text for r in contract.requirements}
    sources = _sources(ref_text)
    patches = []
    for req in contract.requirements:
        prompt = load_prompt(
            "validate", "mutant",
            ticket=ticket, reference=ref_text, public_api=contract.public_api,
            requirement_id=req.id, requirement=req.text,
            sources="\n\n".join(f"### {p}\n```python\n{body}```" for p, body in sources.items()),
            others="\n".join(f"- {k}: {v}" for k, v in others.items() if k != req.id) or "- (none)",
        )
        problem = ""
        for attempt in range(1, MAX_TRIES + 1):
            ask = prompt if attempt == 1 else (
                f"{prompt}\n\nAttempt {attempt} of {MAX_TRIES}. Your previous reply could not be used: {problem}. "
                "Reply with the edits JSON only.")
            diff, problem = _reply_diff(llm(ask, role="mutant", model=model), sources)
            if diff:
                path = out_dir / f"mutant_{contract.side}_{req.id}.patch"
                path.write_text(diff)
                patches.append(Patch(str(path), "mutant", side=contract.side, requirement_id=req.id, model=model))
                break
    return patches


def g6_mutants(pair: Pair, side: str, mutants: list[Patch]) -> GateResult:
    """Run the grader on each mutant (gate="G6", detail["killed"], detail["survivors"]).

    Passes when at least one mutant is killed and none survive. Each survivor is
    judged against the ticket (`equivalence.ticket_equivalence`): if no input
    within the contract grammar tells it apart from the reference, or it meets
    every ticket-derived assertion on the input that does, it's logged as
    equivalent (design §8), not counted. Otherwise it stays a survivor, and
    `detail["survivor_checks"]` has the distinguishing case and the assertions
    it broke, for repair. Whether every requirement has a killed mutant is G7's job.
    """
    grader = pair.graders[side]
    killed: dict[str, list[str]] = {}
    survivors: list[str] = []
    invalid: list[str] = []
    logs: dict[str, str] = {}
    for m in mutants:
        run = sandbox.run_tests(pair.pin, [m.path], [grader], pair_id=pair.seed.pair_id)
        logs[m.path] = run.log_path
        kills = sorted(t for t, kind in run.failed.items() if kind in KILL_KINDS and "::" in t)
        if kills:
            killed[m.path] = kills
        elif run.failed:
            invalid.append(m.path)  # didn't apply, crashed, or failed only with errors: graded nothing
        else:
            survivors.append(m.path)
    by_path = {m.path: m for m in mutants}
    checks = {path: equivalence.ticket_equivalence(pair, side, by_path[path]) for path in survivors}
    equivalent = {path: c["reason"] for path, c in checks.items() if c["verdict"] == equivalence.EQUIVALENT}
    survivors = [path for path in survivors if path not in equivalent]
    detail = {
        "killed": killed,
        "survivors": survivors,
        "equivalent": equivalent,
        "survivor_checks": checks,
        "invalid": invalid,
        "mutant_requirements": {m.path: m.requirement_id for m in mutants},
        "logs": logs,
    }
    return GateResult("G6", passed=bool(killed) and not survivors, detail=detail)
