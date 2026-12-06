"""Data for the engineer flow (pages/factory.py): saved runs, their stage timeline and
one plain sentence per gate. Owner: Dhrumil. No Streamlit here, so it is easy to test.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from factory import adapter_click
from factory.schema import GateResult, Pair, load

ROOT = adapter_click.ROOT
HARBOR_MD = ROOT / "report" / "harbor_validation.md"

# (state key, what the engineer reads). "validate" is the G1-G7 loop, which state.json doesn't list.
STAGES = [
    ("surface", "Read click's public API"),
    ("seed", "Propose a feature and the one rule the twins disagree on"),
    ("G8", "Check click doesn't already have it"),
    ("G9", "Rate how well it fits click"),
    ("contracts", "Write a contract for each twin"),
    ("tickets", "Write the two tickets"),
    ("expectations", "Decide what each ticket expects"),
    ("heldout", "Write wrong fixes to grade the tests with later"),
    ("references", "Write a correct solution for each ticket"),
    ("graders", "Write the tests"),
    ("validate", "Check the tests, repairing them up to twice (G1 to G7)"),
    ("G6h", "Grade the held-out wrong fixes"),
]
_STAGE_OF = {"ticket": "tickets", "reference": "references", "grader": "graders", "expect": "expectations",
             **{g: "validate" for g in ("G1", "G2", "G3", "G4", "G5", "G5s", "G6", "G7", "g5")}}

GATE_NAMES = {"G8": "New to click", "G9": "Fits click", "G1": "Fails before the change",
              "G2": "Passes after the change", "G3": "Stable", "G4": "Public API only",
              "G5": "Tells the twins apart", "G5s": "Search agrees", "G6": "Catches broken versions",
              "G7": "Every rule is tested", "G6h": "Held-out wrong fixes"}


@dataclass
class Run:
    name: str
    pair: Pair
    state: dict = field(default_factory=dict)

    @property
    def status(self) -> str:
        """accepted, rejected or unfinished (a draft that stopped on a provider error or the budget)."""
        return "unfinished" if self.pair.status == "draft" else self.pair.status


def load_runs(runs_dir: Path | None = None) -> dict[str, Run]:
    """Every saved run with a seed, accepted first, then unfinished, then rejected."""
    runs = []
    for p in sorted((runs_dir or adapter_click._runs()).glob("*/pair.json")):
        try:
            pair = load(Pair, p)
            state = json.loads((p.parent / "state.json").read_text(encoding="utf-8"))
        except Exception:  # a half-written run must not take the app down
            continue
        runs.append(Run(p.parent.name, pair, state))
    order = {"accepted": 0, "unfinished": 1, "rejected": 2}
    runs.sort(key=lambda r: (order[r.status], r.name))
    return {r.name: r for r in runs}


def failed_stage(run: Run) -> str | None:
    if run.status != "rejected" or not run.pair.reject_reason:
        return None
    head = run.pair.reject_reason.split(":", 1)[0].strip()
    return _STAGE_OF.get(head, head)


def timeline(run: Run) -> list[tuple[str, str, str]]:
    """(stage, label, status) with status done, failed, stopped or skipped."""
    done = set(run.state.get("done", []))
    if run.pair.gates and any(g.gate in GATE_NAMES and g.gate not in ("G8", "G9") for g in run.pair.gates):
        done.add("validate")
    failed, out, ended = failed_stage(run), [], False
    keys = [k for k, _ in STAGES]
    if failed in keys:  # older runs predate some stages; everything before the failure ran
        done |= set(keys[:keys.index(failed)])
    for key, label in STAGES:
        if ended:
            status = "skipped"
        elif key == failed:
            status, ended = "failed", True
        elif key in done or run.status == "accepted":
            status = "done"
        elif run.status == "unfinished":
            status, ended = "stopped", True
        else:  # rejected at a stage this list doesn't name: show where it got to
            status, ended = "failed", True
        out.append((key, label, status))
    return out


def latest_gates(pair: Pair) -> dict[tuple[str, str | None], GateResult]:
    """The last result of each (gate, side): a repaired grader is re-checked, the last check counts."""
    return {(g.gate, g.detail.get("side")): g for g in pair.gates}


def _n(x) -> int:
    return len(x) if isinstance(x, (list, dict)) else 0


def gate_sentence(g: GateResult) -> str:
    d, ok = g.detail, g.passed
    if g.gate == "G8":
        return "Click has nothing like this yet." if ok else f"Click already has this: {d.get('reason', '')}"
    if g.gate == "G9":
        mean = d.get("mean", "?")
        text = f"A reviewer model rated its fit with click {mean} out of 5"
        return text + (". No human sign-off was done." if ok and d.get("needs_human_signoff") else
                       "." if ok else f", below the bar of 4. {d.get('comment', '')}")
    if g.gate == "G1":
        return (f"Its {_n(d.get('new_failed'))} new tests fail on unchanged click, so they test something new."
                if ok else "Some of its new tests already pass on unchanged click, so they test nothing new.")
    if g.gate == "G2":
        if ok:
            return "The correct solution passes its own tests and all of click's existing tests."
        return (f"{_n(d.get('grader_failed'))} of its tests and {_n(d.get('suite_failed'))} of click's existing "
                "tests fail on the correct solution.")
    if g.gate == "G3":
        return (f"Same result in {d.get('runs', 'several')} repeated runs." if ok else
                f"{_n(d.get('unstable'))} tests gave different results across repeated runs.")
    if g.gate == "G4":
        return ("The tests use only click's public API." if ok else
                f"The tests reach into {_n(d.get('private_uses'))} private parts of click.")
    if g.gate == "G5":
        return ("Each twin's solution fails the other ticket's tests, so the tests tell the twins apart."
                if ok else "The tests can't tell the twins apart: a solution from the wrong ticket would pass.")
    if g.gate == "G5s":
        return ("An automatic search found behaviour differences only where the tickets disagree." if ok else
                "An automatic search found differences the tickets don't explain.")
    if g.gate == "G6":
        killed, survived, equal = _n(d.get("killed")), _n(d.get("survivors")), _n(d.get("equivalent"))
        text = f"Caught {killed} of {killed + survived + equal} deliberately broken versions"
        if not ok:
            return text + f"; {survived or 'some'} slipped past the tests."
        return text + (f"; {equal} behaved the same as the correct code on every allowed input." if equal else ".")
    if g.gate == "G7":
        missing = sorted(set(d.get("missing_kills") or []) | set(d.get("missing_tests") or []))
        return ("Every rule in the ticket has a test, and a broken version of it gets caught." if ok else
                f"No test catches a broken version of {', '.join(missing) or 'some rules'}.")
    if g.gate == "G6h":
        return heldout_sentence(d)
    return "Passed." if ok else "Failed."


def heldout_sentence(d: dict) -> str:
    rows = [r for r in (d.get("per_patch") or {}).values() if r.get("kind") == "heldout_wrong" and "verdict" not in r]
    if not rows:
        return "No held-out wrong fixes could be graded for this ticket."
    caught = len(rows) - d.get("final_accepted_wrong", 0)
    text = f"Rejected {caught} of {len(rows)} wrong fixes that were written before the tests existed"
    alt = d.get("valid_alt_passes")
    return text + ("; accepted a correct solution with a different design." if alt else
                   "; no usable alternative design to check against." if alt is None else
                   "; but also rejected a correct alternative design.")


def reject_sentence(run: Run) -> str:
    """Why a rejected pair stopped, in one line."""
    reason = run.pair.reject_reason or ""
    head, _, tail = reason.partition(":")
    tail = tail.strip()
    failed = [g for g in run.pair.gates if not g.passed]
    if failed and (not tail or tail[0] in "{[" or tail.isdigit()):
        return gate_sentence(failed[-1])
    first = tail.splitlines()[0] if tail else head
    if "Probe raised unexpected exception" in first or "Traceback" in tail:
        return "The correct solution crashed on the disputed case, three times in a row."
    if re.search(r"(Expecting|Invalid control|delimiter|JSON)", first):
        return "The model sent broken JSON and the retries ran out."
    return first[:220] + ("…" if len(first) > 220 else "")


def harbor_rows(pair_id: str, md: Path = HARBOR_MD) -> dict[str, dict]:
    """side -> fail_to_pass, pass_to_pass, nop and oracle from the Harbor validation table."""
    if not md.exists():
        return {}
    out = {}
    for line in md.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 5 and re.fullmatch(rf"click-{re.escape(pair_id)}-([AB])", cells[0]):
            out[cells[0][-1]] = dict(zip(("fail_to_pass", "pass_to_pass", "nop", "oracle"), cells[1:]))
    return out


def spent(pair_id: str) -> float:
    """Recorded model spend for the pair (calls served from the cache cost nothing)."""
    path = adapter_click._runs() / "costs.jsonl"
    if not path.exists():
        return 0.0
    rows = (json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line)
    return sum(r.get("usd", 0) for r in rows if r.get("pair_id") == pair_id)


def differing_lines(a: str, b: str) -> tuple[set[str], set[str]]:
    """Non-blank lines found in only one of the two tickets."""
    la, lb = ({ln.strip() for ln in t.splitlines() if ln.strip()} for t in (a, b))
    return la - lb, lb - la
