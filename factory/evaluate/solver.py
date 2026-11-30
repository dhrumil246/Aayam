"""Blind solver: write a patch from a ticket and the base repo only. Owner: Heet.

The model never writes a diff by hand. It names the files it wants, then
returns exact search/replace edits; we build the unified diff with difflib,
which is far more reliable than model-written hunks. The same loop writes
held-out patches (heldout.py) with a different task text.
"""
from __future__ import annotations

import difflib
import json
import subprocess
from pathlib import Path

from factory import adapter_click, sandbox
from factory.llm import _parse_json, llm_json, load_prompt
from factory.schema import Patch, RepoPin

MAX_ITERATIONS = 3
SOURCE_ROOT = "src/click/"


def _git(pin: RepoPin, *args: str) -> str:
    return subprocess.run(["git", "-C", str(adapter_click.repo_dir(pin)), *args],
                          capture_output=True, text=True, encoding="utf-8", check=True).stdout


def source_files(pin: RepoPin) -> list[str]:
    return [f for f in _git(pin, "ls-tree", "-r", "--name-only", pin.sha, SOURCE_ROOT).splitlines()
            if f.endswith(".py")]


def to_diff(sources: dict[str, str], edits: list[dict]) -> str:
    """Apply exact search/replace edits and return a git-style unified diff. Raises ValueError."""
    new = dict(sources)
    for e in edits:
        path, old, repl = e.get("path"), e.get("old"), e.get("new")
        if path not in new or not isinstance(old, str) or not isinstance(repl, str):
            raise ValueError(f"bad edit for {path!r}: needs a requested file and string old/new")
        if new[path].count(old) != 1:
            raise ValueError(f"`old` must appear exactly once in {path} (found {new[path].count(old)})")
        new[path] = new[path].replace(old, repl)
    diff = "".join(
        "".join(difflib.unified_diff(sources[p].splitlines(True), new[p].splitlines(True), f"a/{p}", f"b/{p}"))
        for p in sorted(new) if new[p] != sources[p])
    if not diff:
        raise ValueError("the edits change nothing")
    return diff


def edits_from_reply(text: str) -> list[dict] | None:
    """The `edits` list from a JSON reply (bare or in a ```json block); None if it isn't edits JSON."""
    try:  # lenient: models put raw newlines in code strings, or junk after the JSON
        data = _parse_json(text)
    except json.JSONDecodeError:
        return None
    return data["edits"] if isinstance(data, dict) and isinstance(data.get("edits"), list) else None


def write_patch(task: str, pin: RepoPin, out: Path, *, role: str, model: str | None = None,
                run_suite: bool = False) -> tuple[Path, str | None]:
    """Ask for files, then edits; check the patch applies (and optionally click's suite).

    Returns (patch path, last error or None). Every failure goes back to the
    model, up to MAX_ITERATIONS attempts in total.
    """
    files = source_files(pin)
    try:
        picked = llm_json(load_prompt("evaluate", "pick_files", task=task, files="\n".join(files)),
                          role=role, model=model)
    except json.JSONDecodeError:  # still not JSON after llm_json's retry: fall back to core.py
        picked = {}
    wanted = [f for f in (picked.get("files", []) if isinstance(picked, dict) else []) if f in files][:6]
    sources = {f: _git(pin, "show", f"{pin.sha}:{f}") for f in wanted or [f"{SOURCE_ROOT}core.py"]}
    prompt = load_prompt("evaluate", "edit", task=task,
                         sources="\n\n".join(f"### {p}\n```python\n{s}```" for p, s in sources.items()))
    out.parent.mkdir(parents=True, exist_ok=True)
    ask, error, reply = prompt, None, None
    for attempt in range(1, MAX_ITERATIONS + 1):
        try:
            # Inside the try: empty or cut-off JSON is a failed attempt the model can fix,
            # not a ValueError that rejects the whole pair.
            reply = llm_json(ask, role=role, model=model)
            out.write_text(to_diff(sources, reply.get("edits", []) if isinstance(reply, dict) else []),
                           newline="\n")
            ok, msg = sandbox.apply_check(pin, str(out))
            error = None if ok else f"the patch does not apply: {msg}"
            if not error and run_suite:
                run = sandbox.run_tests(pin, [str(out)])
                error = f"click's existing tests now fail: {sorted(run.failed)[:10]}" if run.failed else None
        except json.JSONDecodeError as e:
            error = f"your reply was not valid JSON ({e}); it may have been cut off, so keep the edits small"
        except ValueError as e:
            error = str(e)
        if error is None:
            return out, None
        ask = (f"{prompt}\n\nAttempt {attempt + 1} of {MAX_ITERATIONS}. Your previous edits failed: {error}\n"
               f"Previous reply: {json.dumps(reply)[:4000]}\nReply with corrected JSON only.")
    if not out.exists():
        out.write_text("", newline="\n")  # nothing usable; diagnose() reports solver_failed_to_build
    return out, error


def blind_solve(ticket: str, pin: RepoPin, model: str, out: Path) -> Patch:
    """Solve one ticket blind: only the ticket and the base repo, no pair id, twin or hidden tests."""
    task = load_prompt("evaluate", "solver", ticket=ticket)
    path, _ = write_patch(task, pin, out, role="solver", model=model, run_suite=True)
    return Patch(str(path), "solver", model=model)
