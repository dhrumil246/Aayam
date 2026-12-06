"""Break-the-grader demo (design §12). Owner: Heet.  Run: streamlit run demo/app.py

Works with FACTORY_OFFLINE=1: it reads saved runs and packages, and the live
screens only call Docker (worker / sandbox / differential search), never a model.
"""
from __future__ import annotations

import dataclasses
import difflib
import html
import json
import shlex
import tempfile
from collections import Counter
from pathlib import Path

import streamlit as st

from factory import adapter_click, export, sandbox, worker
from factory.schema import Contract, Invocation, Pair, Patch, Seed, load
from factory.validate import search

ROOT = adapter_click.ROOT
GOLDEN = ROOT / "fixtures" / "golden"


def golden_pair() -> Pair:
    seed = json.loads((GOLDEN / "seed.json").read_text())
    return Pair(seed=Seed(**{k: seed[k] for k in Seed.__dataclass_fields__}), pin=adapter_click.PIN,
                contracts={s: load(Contract, GOLDEN / f"contract_{s}.json") for s in "AB"},
                tickets={s: (GOLDEN / f"ticket_{s}.md").read_text() for s in "AB"},
                references={s: Patch(str(GOLDEN / f"ref_{s}.patch"), "reference", side=s) for s in "AB"},
                graders={s: str(GOLDEN / "graders" / f"test_{s}.py") for s in "AB"})


def pairs() -> dict[str, tuple[Pair, dict]]:
    found = {"golden: conflict-format-flags": (golden_pair(), {})}
    for p in sorted(adapter_click._runs().glob("*/pair.json")):
        state = p.parent / "state.json"
        found[p.parent.name] = (load(Pair, p), json.loads(state.read_text()) if state.exists() else {})
    return found


@st.cache_data(show_spinner="Running both patched copies of click in Docker…")
def run_both(pair_key: str, argv: tuple[str, ...]) -> dict[str, dict]:
    pair = PAIRS[pair_key][0]
    return {s: dataclasses.asdict(worker.fresh_call(pair.pin, pair.references[s].path, pair.contracts[s].demo_app,
                                                    Invocation(list(argv)))) for s in "AB"}


def outcome_box(side: str, o: dict) -> None:
    st.markdown(f"**Reference {side}**: exit code `{o['exit_code']}`"
                + (f", exception `{o['exception_type']}`" if o.get("exception_type") else ""))
    st.code(o["output"] or "(no output)", language="text")


def highlighted(ticket: str, other: str) -> str:
    """The ticket with every line the twin doesn't share marked."""
    theirs = set(other.splitlines())
    # Wrapped in a <div> so Markdown leaves it alone: unwrapped, the ticket's "# title" first line
    # turned the whole ticket into one giant heading.
    return '<div style="font-size:0.95rem;line-height:1.5">' + "<br>".join(
        f"<mark>{html.escape(line)}</mark>" if line.strip() and line not in theirs
        else html.escape(line) for line in ticket.splitlines()) + "</div>"


def pytest_file(pair: Pair, inv: Invocation, expected: dict) -> str:
    return (pair.contracts["A"].demo_app + "\n\nfrom click.testing import CliRunner\n\n\n"
            "def test_found_case():\n"
            f"    r = CliRunner().invoke(cli, {inv.argv!r}, env={inv.env!r}, input={inv.input!r})\n"
            f"    assert r.exit_code == {expected['exit_code']!r}\n"
            f"    assert {expected['output'].strip()!r} in r.output\n")


st.set_page_config(page_title="Twin-ticket factory demo", layout="wide")
if "pair_key" in st.session_state:
    # Running inside the one app (factory/ui): follow its "Feature to explore" picker instead of adding a
    # second one. Its list also has the exported pairs, rebuilt from packages/ (Urja, 6 Dec, Heet's OK).
    from factory.ui import shared
    saved = pairs()
    PAIRS = {n: (p, saved.get(n, (p, {}))[1]) for n, p in shared.load_pairs().items()}
    key = st.session_state["pair_key"] if st.session_state["pair_key"] in PAIRS else next(iter(PAIRS))
else:
    PAIRS = pairs()
    key = st.sidebar.selectbox("Pair", list(PAIRS))
pair, state = PAIRS[key]
st.sidebar.caption(f"click {pair.pin.tag} @ `{pair.pin.sha[:12]}` · status: {pair.status}")

tabs = st.tabs(["1 · Tickets", "2 · Validation", "3 · Pivot probe", "4 · M1 before/after",
                "5 · Break the grader", "6 · Diagnosis & numbers"])

with tabs[0]:
    st.header("Two tickets, one differing rule")
    cols = st.columns(2)
    for col, s in zip(cols, "AB"):
        with col:
            st.subheader(f"Ticket {s}")
            st.markdown(highlighted(pair.tickets[s], pair.tickets["B" if s == "A" else "A"]), unsafe_allow_html=True)

with tabs[1]:
    st.header("Basic validation matrix")
    rows = [{"gate": g.gate, "side": g.detail.get("side") or "pair", "passed": g.passed} for g in pair.gates]
    if rows:
        st.dataframe(rows, width="stretch", hide_index=True)
    else:
        st.info("No saved gate results for this pair yet: run `python -m factory generate` first.")
    pkgs = sorted((ROOT / "packages").glob(f"click-{pair.seed.pair_id}-*"))
    if pkgs and st.button("Replay a package's evidence (no model calls)"):
        with st.spinner("Re-running every saved result in Docker…"):
            result = export.replay(pkgs[0])
        (st.success if result["matches"] else st.error)(f"{pkgs[0].name}: matches = {result['matches']}")
        if result["diffs"]:
            st.json(result["diffs"])

with tabs[2]:
    st.header("Pivot probe")
    probe = pair.contracts["A"].probe
    st.markdown(f"The factory runs `cli {shlex.join(probe.argv)}` through **both** real patched copies of click.")
    st.radio("Read the highlighted sentences. What will each ticket's reference do?",
             ["A errors, B succeeds", "Both error", "Both succeed", "A succeeds, B errors"], index=None, key="guess")
    if st.button("Reveal", disabled=st.session_state.get("guess") is None):
        out = run_both(key, tuple(probe.argv))
        for col, s in zip(st.columns(2), "AB"):
            with col:
                outcome_box(s, out[s])

with tabs[3]:
    st.header("Milestone M1: the factory improves a weak grader")
    m1 = ROOT / "docs" / "m1.md"
    st.markdown(m1.read_text() if m1.exists() else "`docs/m1.md` isn't written yet (Urja's Task).")
    g6h = [g for g in pair.gates if g.gate == "G6h"]
    for g in g6h:
        st.metric(f"Side {g.detail.get('side')}: held-out wrong patches accepted, initial → final grader",
                  f"{g.detail.get('initial_accepted_wrong')} → {g.detail.get('final_accepted_wrong')}")

with tabs[4]:
    st.header("Break the grader")
    text = st.text_input("Type a click invocation for the demo app", value=shlex.join(pair.contracts["A"].probe.argv))
    try:
        argv = shlex.split(text)
    except ValueError as e:
        st.error(f"Can't parse that: {e}")
        argv = None
    if argv is not None:
        st.markdown(f"Parsed argv: `{json.dumps(argv)}`")
        if st.button("Run both"):
            out = run_both(key, tuple(argv))
            for col, s in zip(st.columns(2), "AB"):
                with col:
                    outcome_box(s, out[s])
    if st.button("Find a small difference", type="primary"):
        c = pair.contracts["A"]
        with st.spinner("Hypothesis is searching, shrinking and replaying in fresh processes…"):
            found = search.diff_search(pair.pin, pair.references["A"].path, pair.references["B"].path,
                                       c.demo_app, c.grammar)
        st.session_state["finding"] = dataclasses.asdict(found[0]) if found else None
        if not found:
            st.warning("No distinguishing case found within budget (that doesn't prove there is none).")
    if finding := st.session_state.get("finding"):
        inv = Invocation(**finding["invocation"])
        st.success(f"Smallest case found: `cli {shlex.join(inv.argv)}`")
        for col, (s, o) in zip(st.columns(2), (("A", finding["outcome_a"]), ("B", finding["outcome_b"]))):
            with col:
                outcome_box(s, o)
        src = pytest_file(pair, inv, finding["outcome_a"])
        st.code(src, language="python")
        st.download_button("Download as a pytest file", src, file_name="test_found_case.py")
        if st.button("Run this test against both references"):
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "test_found_case.py"
                path.write_text(src)
                for s in "AB":
                    run = sandbox.run_tests(pair.pin, [pair.references[s].path], [str(path)])
                    (st.success if not run.failed else st.error)(
                        f"Reference {s}: {'passes' if not run.failed else 'fails'} the exported test")

with tabs[5]:
    st.header("Fairness: blind solver and three-way diagnosis")
    solved = (state.get("solver") or {})
    if not solved:
        st.info("No blind-solver results for this pair yet: run `python -m factory evaluate <pair_id> --models …`.")
    shown = set()
    for k, r in solved.items():
        d = r["diagnosis"]
        if d["verdict"] in shown:
            continue
        shown.add(d["verdict"])
        with st.expander(f"{d['verdict']} · {k}"):
            st.write(d.get("rationale", ""))
            if d.get("finding"):
                st.json(d["finding"])
            if d.get("suggested_fix"):
                st.markdown(f"**Suggested fix:** {d['suggested_fix']}")
    counts = Counter(r["diagnosis"]["verdict"] for r in solved.values())
    cols = st.columns(5)
    for col, v in zip(cols, ["pass", "solver_mistake", "grader_mistake", "ambiguous_ticket", "solver_failed_to_build"]):
        col.metric(v.replace("_", " "), counts.get(v, 0))
    report = ROOT / "report" / "index.html"
    if report.exists():
        st.caption(f"Full numbers: open `{report}` (built with `python -m factory report`).")
