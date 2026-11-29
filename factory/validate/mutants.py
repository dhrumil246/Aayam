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
from factory.validate import equivalence, search

MAX_TRIES = 3  # first try + 2 retries
KILL_KINDS = ("assertion", "missing_api")
# click itself failed to load with the patch: a broken edit, not a plausible wrong implementation.
LOAD_ERRORS = {"SyntaxError", "IndentationError", "TabError", "ImportError", "ModuleNotFoundError"}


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


def _compile_problem(sources: dict[str, str], edits: list[dict]) -> str:
    """Apply the (already validated) edits and compile each changed .py file; never runs it."""
    new = dict(sources)
    for e in edits:
        new[e["path"]] = new[e["path"]].replace(e["old"], e["new"])
    for path, text in new.items():
        if path.endswith(".py") and text != sources[path]:
            try:
                compile(text, path, "exec")
            except SyntaxError as err:
                return f"the edited {path} doesn't compile: {type(err).__name__}: {err.msg} at line {err.lineno}"
    return ""


def _reply_diff(text: str, sources: dict[str, str]) -> tuple[str | None, str]:
    """(diff, problem): edits JSON is built into a diff by difflib; a plain diff reply still works.

    Edits that produce a file Python can't compile come back as a problem, so
    the model is told the exact error before anything runs.
    """
    edits = edits_from_reply(text)
    if edits is None:
        diff = _extract_diff(text)
        return diff, "" if diff else "it had neither edits JSON nor a unified diff"
    try:
        diff = to_diff(sources, edits)
    except ValueError as e:
        return None, str(e)
    if problem := _compile_problem(sources, edits):
        return None, problem
    return diff, ""


def _behaviour_problem(contract: Contract, reference: Patch, path: Path, req_id: str) -> tuple[str, bool]:
    """(problem, keep_as_fallback) for a candidate mutant; ("", True) when it's usable.

    Runs the differential search against the reference (Docker). A mutant that
    behaves exactly like the reference on every input tried, or that click
    can't even load, isn't the wrong implementation we asked for.
    """
    try:
        findings = search.diff_search(adapter_click.PIN, reference.path, str(path),
                                      contract.demo_app, contract.grammar)
    except ValueError as e:  # the worker couldn't apply it
        return f"the edits don't apply to the original source ({e})", False
    if not findings:
        return (f"it behaves exactly like the correct implementation on every input tried with the demo app, "
                f"so it doesn't break {req_id}. Change the behaviour {req_id} describes"), True
    out = findings[0].outcome_b
    if out.exception_type in LOAD_ERRORS:
        last = (out.output.strip().splitlines() or [""])[-1]
        return f"click doesn't load with it ({out.exception_type}: {last[:200]}). Fix the code", False
    if out.exception_type == "Timeout":  # the worker got no answer: click crashed on import, or it hangs
        return ("click crashes or hangs with it (no result for a simple command line). "
                "Check the code imports cleanly and every loop ends"), False
    return "", True


def make_mutants(contract: Contract, ticket: str, reference: Patch, out_dir: Path) -> list[Patch]:
    """Write one plausible wrong patch per requirement into `out_dir`.

    Each candidate is checked against the reference with the differential
    search. If it changes nothing on the inputs tried, doesn't load, or
    doesn't apply, the model is asked again with that reason. After the
    retries, a mutant that still changes nothing is kept (G6 then logs it as
    equivalent); a requirement with no usable mutant at all is skipped, and G7
    reports it as having no killed mutant.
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
            requirement_id=req.id, requirement=req.text, demo_app=contract.demo_app,
            sources="\n\n".join(f"### {p}\n```python\n{body}```" for p, body in sources.items()),
            others="\n".join(f"- {k}: {v}" for k, v in others.items() if k != req.id) or "- (none)",
        )
        path = out_dir / f"mutant_{contract.side}_{req.id}.patch"
        problem, fallback = "", None
        for attempt in range(1, MAX_TRIES + 1):
            ask = prompt if attempt == 1 else (
                f"{prompt}\n\nAttempt {attempt} of {MAX_TRIES}. Your previous reply could not be used: {problem}. "
                "Reply with the edits JSON only.")
            diff, problem = _reply_diff(llm(ask, role="mutant", model=model), sources)
            if not diff:
                continue
            path.write_text(diff)
            problem, keep = _behaviour_problem(contract, reference, path, req.id)
            if not problem:
                fallback = None
                break
            fallback = diff if keep else fallback
        else:
            if fallback is None:
                path.unlink(missing_ok=True)
                continue
            path.write_text(fallback)  # changes nothing we could see: G6 will log it as equivalent
        patches.append(Patch(str(path), "mutant", side=contract.side, requirement_id=req.id, model=model))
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
