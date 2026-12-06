"""The factory, the way an engineer uses it: Request, Tickets, Generate, Evidence, Ship. Owner: Dhrumil.

The left rail lists every saved run; the stepper walks one of them from the feature request to
the shipped Harbor tasks. Recorded runs replay offline. A live run (`python -m factory ui --live`)
starts `python -m factory generate` and the same Generate screen follows it as it writes state.json.
"""
from __future__ import annotations

import filecmp
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import streamlit as st

from factory import adapter_click
from factory.cli import FAMILIES
from factory.ui import explain, flow, shared

STEPS = ["Request", "Tickets", "Generate", "Evidence", "Ship"]
LIVE = os.environ.get("FACTORY_LIVE") == "1"
DOT = {"accepted": ":green[●]", "unfinished": ":orange[●]", "rejected": ":gray[●]"}
ICON = {"done": ":green[:material/check_circle:]", "failed": ":red[:material/cancel:]",
        "stopped": ":orange[:material/pause_circle:]", "running": ":blue[:material/progress_activity:]",
        "waiting": ":gray[:material/radio_button_unchecked:]", "skipped": ":gray[:material/radio_button_unchecked:]"}
MARK = "background:oklch(0.93 0.07 85);color:inherit;padding:0 0.15em;border-radius:3px"
SIDE_GATES = ["G1", "G2", "G3", "G4", "G6", "G7", "G6h"]


@st.cache_resource(show_spinner=False, ttl=30)
def runs() -> dict[str, flow.Run]:
    return flow.load_runs()


# ---- rail ----------------------------------------------------------------------------------

def _go(step: str) -> None:
    st.session_state.step = step


def _new_feature() -> None:
    st.session_state.sel = None
    for k in [k for k in st.session_state if str(k).startswith("pick:")]:
        st.session_state[k] = None


def _picked(key: str) -> None:
    st.session_state.sel = st.session_state[key]


def rail(all_runs: dict[str, flow.Run]) -> str | None:
    sel = st.session_state.setdefault("sel", next(iter(all_runs), None))
    st.session_state.setdefault("step", STEPS[0])
    with st.sidebar:
        st.button("New feature", icon=":material/add:", on_click=_new_feature, width="stretch",
                  type="primary" if sel is None else "secondary")
        counts = {s: sum(r.status == s for r in all_runs.values()) for s in DOT}
        views = {"all": len(all_runs), **counts}
        show = st.selectbox("Show", list(views), key="show", format_func=lambda v: f"{v.capitalize()} ({views[v]})")
        names = [n for n, r in all_runs.items() if show == "all" or r.status == show]
        if names:
            key = f"pick:{show}"
            st.radio("Pairs", names, key=key, index=names.index(sel) if sel in names else None,
                     format_func=lambda n: f"{DOT[all_runs[n].status]} {n}", on_change=_picked, args=(key,),
                     label_visibility="collapsed")
        else:
            st.caption("No pairs here yet.")
    return st.session_state.sel


# ---- shared pieces -------------------------------------------------------------------------

def timeline_md(rows: list[tuple[str, str, str]]) -> str:
    out = []
    for key, label, status in rows:
        tag = f" `{key}`" if key.startswith("G") else ""
        text = f":gray[{label}]" if status in ("skipped", "waiting") else label
        note = {"failed": " · **stopped the pair**", "stopped": " · **stopped here**",
                "running": " · running…"}.get(status, "")
        out.append(f"{ICON[status]} {text}{tag}{note}")
    return "  \n".join(out)


def outcome(run: flow.Run) -> None:
    if run.status == "accepted":
        st.success("**Accepted.** Every gate passed for both tickets.", icon=":material/verified:")
    elif run.status == "rejected":
        st.error(f"**Rejected.** {flow.reject_sentence(run)}", icon=":material/block:")
    else:
        where = next((label for _, label, s in flow.timeline(run) if s == "stopped"), "the next stage")
        st.warning(f"**Unfinished.** It stopped before “{where}” on a provider error or the budget, and "
                   f"resumes from there with `python -m factory generate --family {run.pair.seed.family} "
                   f"--pair-id {run.name}`.", icon=":material/pause_circle:")


def title_of(run: flow.Run) -> str:
    ticket = run.pair.tickets.get("A", "")
    return explain.ticket_title(ticket) if ticket else run.pair.seed.feature.split(". ")[0][:90] or run.name


def highlighted(ticket: str, only: set[str]) -> str:
    out = []
    for line in ticket.splitlines():
        if m := re.match(r"^(#+)\s", line):  # the page has its own title: tickets read at section size
            line = "#" * min(len(m.group(1)) + 3, 6) + line[len(m.group(1)):]
        if line.strip().lstrip("#").strip() in {x.lstrip("#").strip() for x in only}:
            pre, rest = re.match(r"^(\s*(?:#+|[-*]|\d+\.)?\s*)(.*)$", line).groups()
            line = f"{pre}<mark style='{MARK}'>{rest}</mark>"
        out.append(line)
    return "\n".join(out)


# ---- steps ---------------------------------------------------------------------------------

def step_request(run: flow.Run) -> None:
    seed, pin = run.pair.seed, run.pair.pin
    st.subheader("Feature request")
    st.markdown(seed.feature or "_No feature text was saved for this run._")
    st.caption(f"Repository `{pin.repo}` · {pin.tag} · commit `{pin.sha[:12]}` · area: "
               f"{shared.FAMILY_WORDS.get(seed.family, seed.family)}")
    st.markdown("**The one rule the two tickets disagree on**")
    for col, side, policy, reason in zip(st.columns(2, gap="large"), "AB", (seed.policy_a, seed.policy_b),
                                         (seed.reason_a, seed.reason_b)):
        with col:
            st.markdown(f"**Ticket {side}:** {explain.plain_rule(policy)}")
            if reason:
                st.caption(f"Why: {reason}")
    st.button("Next: review the tickets", icon=":material/arrow_forward:", type="primary",
              on_click=_go, args=("Tickets",))


def step_tickets(run: flow.Run) -> None:
    pair = run.pair
    if set(pair.tickets) != {"A", "B"}:
        st.info(f"This pair stopped before its tickets were written. {flow.reject_sentence(run)}",
                icon=":material/info:")
        return
    if set(pair.contracts) == {"A", "B"}:
        st.subheader("The rule that differs")
        for col, s in zip(st.columns(2, gap="large"), "AB"):
            req = pair.contracts[s].pivot()
            with col, st.container(border=True):
                text = re.sub(r"^Policy [AB]\s+", "", req.text)  # contracts name the policy; tickets don't
                st.markdown(f"**Ticket {s}** · {req.id}  \n{explain.plain_rule(text[:1].upper() + text[1:])}")
        st.caption("Every other rule is the same in both tickets. Lines that differ are highlighted below.")
    only_a, only_b = flow.differing_lines(pair.tickets["A"], pair.tickets["B"])
    for col, s, only in zip(st.columns(2, gap="large"), "AB", (only_a, only_b)):
        with col:
            st.markdown(f"**Ticket {s}**")
            with st.container(border=True, height=460):
                st.markdown(highlighted(pair.tickets[s], only), unsafe_allow_html=True)
    st.button("Approve and generate", icon=":material/play_arrow:", type="primary",
              on_click=lambda: st.session_state.update(step="Generate", replay=run.name, frame=0))
    st.caption("This is a recorded run: its tickets were approved as written, and Generate replays what happened.")


def replay_frame(run: flow.Run) -> None:
    """One frame of the replay; a timed fragment, so the previous step's widgets clear first."""
    rows = flow.timeline(run)
    stop = next((i for i, (_, _, s) in enumerate(rows) if s in ("failed", "stopped")), len(rows))
    i = st.session_state.get("frame", 0)
    st.markdown(timeline_md([(k, label, "done" if j < i else "running" if j == i < stop else s if j == i
                              else "waiting") for j, (k, label, s) in enumerate(rows)]))
    if i >= stop:
        st.session_state.update(replay=None, frame=0)
        st.rerun()
    st.session_state.frame = i + 1


def step_generate(run: flow.Run) -> None:
    st.subheader("Pipeline")
    if st.session_state.get("replay") == run.name:
        st.fragment(replay_frame, run_every=0.4)(run)
        return
    st.markdown(timeline_md(flow.timeline(run)))
    outcome(run)
    cost = flow.spent(run.name)
    st.caption((f"Recorded model spend for this pair: ${cost:.3f}. " if cost else
                "No paid calls for this pair were recorded on this machine. ") +
               "Replays use the call cache and spend nothing.")
    left, right = st.columns([1, 4])
    left.button("Replay", icon=":material/replay:", on_click=lambda: st.session_state.update(replay=run.name, frame=0))
    if run.status == "accepted":
        right.button("Next: review the evidence", icon=":material/arrow_forward:", type="primary",
                     on_click=_go, args=("Evidence",))


def gate_rows(gates: list) -> None:
    for g in gates:
        icon = ICON["done"] if g.passed else ICON["failed"]
        st.markdown(f"{icon} **{flow.GATE_NAMES.get(g.gate, g.gate)}** `{g.gate}`  \n{flow.gate_sentence(g)}")


def step_evidence(run: flow.Run) -> None:
    latest = flow.latest_gates(run.pair)
    if not latest:
        st.info(f"No gate ran for this pair. {flow.reject_sentence(run)}", icon=":material/info:")
        return
    passed = sum(g.passed for g in latest.values())
    st.subheader(f"{passed} of {len(latest)} checks passed")
    shared_gates = [latest[k] for k in [("G8", None), ("G9", None), ("G5", None), ("G5s", None)] if k in latest]
    if shared_gates:
        st.markdown("**The feature and the twins**")
        gate_rows(shared_gates)
    sides = [s for s in "AB" if any((g, s) in latest for g in SIDE_GATES)]
    for col, s in zip(st.columns(2, gap="large"), sides):
        with col:
            st.markdown(f"**Ticket {s}'s tests**")
            gate_rows([latest[(g, s)] for g in SIDE_GATES if (g, s) in latest])
    st.divider()
    if run.name in shared.pair_names() and "try" in shared.PAGES:
        st.markdown("**See it yourself:** run any command on both correct solutions and compare.")
        if st.button("Run a command on both twins", icon=":material/terminal:"):
            st.session_state[shared.KEY] = run.name
            st.switch_page(shared.PAGES["try"])
    if run.status == "accepted":
        st.button("Next: ship it", icon=":material/arrow_forward:", type="primary", on_click=_go, args=("Ship",))


def _rebuild(pair_id: str) -> tuple[bool, str]:
    """Export and build the Harbor tasks again in a temporary folder, then compare with tasks/.
    Nothing committed is touched; a match shows the tasks are reproducible from the saved run."""
    out = Path(tempfile.mkdtemp(prefix="factory-rebuild-"))
    pkgs = [str(out / "packages" / f"click-{pair_id}-{s}") for s in "AB"]
    cmds = [[sys.executable, "-m", "factory", "export", pair_id, "--out", str(out / "packages")],
            [sys.executable, "-m", "factory.harbor", *pkgs, "--out", str(out / "tasks")]]
    for cmd in cmds:
        p = subprocess.run(cmd, cwd=adapter_click.ROOT, capture_output=True, text=True, timeout=600)
        if p.returncode:
            return False, (p.stdout + p.stderr)[-3000:]
    diffs = []
    for s in "AB":
        new, old = out / "tasks" / f"click-{pair_id}-{s}", adapter_click.ROOT / "tasks" / f"click-{pair_id}-{s}"
        files = {f.relative_to(new) for f in new.rglob("*") if f.is_file()} | \
                {f.relative_to(old) for f in old.rglob("*") if f.is_file()}
        diffs += [f"{new.name}/{f}" for f in sorted(files)
                  if not ((new / f).is_file() and (old / f).is_file() and filecmp.cmp(new / f, old / f, shallow=False))]
    return not diffs, "\n".join(diffs)


def step_ship(run: flow.Run) -> None:
    if run.status != "accepted":
        st.info(f"Only accepted pairs ship. This one is {run.status}.", icon=":material/info:")
        return
    rows = flow.harbor_rows(run.name)
    st.subheader("Harbor tasks")
    if rows:
        st.dataframe([{"task": f"tasks/click-{run.name}-{s}", "tests that must start passing": r["fail_to_pass"],
                       "existing tests kept": r["pass_to_pass"], "nop": r["nop"], "oracle": r["oracle"]}
                      for s, r in sorted(rows.items())], hide_index=True, width="stretch")
        st.caption("`nop` changes nothing and scores 0.0; `oracle` applies the correct solution and scores 1.0. "
                   "So the task is neither passed for free nor impossible.")
    else:
        st.caption("This pair has no Harbor check recorded yet.")
    st.code(f"harbor run -p tasks/click-{run.name}-A -a oracle -k 1 -o jobs/ --no-delete -y", language="bash")
    if st.button("Rebuild and compare", icon=":material/build:",
                 help="Exports the pair again and builds its Harbor tasks in a temporary folder (about a minute, "
                      "in Docker, no model calls), then compares them with the committed tasks/ folders."):
        with st.spinner("Rebuilding from the saved run…"):
            ok, text = _rebuild(run.name)
        if ok:
            st.success("Rebuilt from the saved run: identical to the committed task folders.", icon=":material/check:")
        else:
            st.error("The rebuild differs from the committed task folders, or failed:", icon=":material/error:")
            st.code(text or "(no output)")
    st.markdown("**Next, once connected**")
    a, b = st.columns(2)
    a.button("Open a draft PR with the tests", icon=":material/merge:", disabled=True, width="stretch")
    a.caption("Only the tests go in the PR, never the correct solution: it is the answer key.")
    b.button("Close the Jira issue", icon=":material/task_alt:", disabled=True, width="stretch")
    b.caption("Moves the issue to Done once nop scores 0.0 and oracle scores 1.0.")


# ---- new feature (and a live run) ----------------------------------------------------------

def _start(family: str) -> None:
    rd = adapter_click._runs()
    log = rd / "adhoc" / "ui-live.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k != "FACTORY_OFFLINE"}
    proc = subprocess.Popen([sys.executable, "-m", "factory", "generate", "--family", family],
                            cwd=adapter_click.ROOT, env=env, stdout=log.open("w"), stderr=subprocess.STDOUT)
    st.session_state.live = {"proc": proc, "before": {p.name for p in rd.iterdir()}, "log": log}


@st.fragment(run_every=2)
def live_progress() -> None:
    job = st.session_state.get("live")
    if not job:
        return
    rd = adapter_click._runs()
    new = sorted((p for p in rd.iterdir() if p.name not in job["before"] and (p / "pair.json").exists()),
                 key=lambda p: p.stat().st_mtime)
    running = job["proc"].poll() is None
    st.subheader("Pipeline" + (" · running" if running else ""))
    run = flow.load_runs(rd).get(new[-1].name) if new else None
    if run is None:
        st.markdown(timeline_md([(k, label, "running" if i == 0 else "waiting")
                                 for i, (k, label) in enumerate(flow.STAGES)]))
    else:
        rows = flow.timeline(run)
        if running:
            first = next((i for i, (_, _, s) in enumerate(rows) if s != "done"), None)
            rows = [(k, label, "running" if i == first else s if s == "done" else "waiting")
                    for i, (k, label, s) in enumerate(rows)]
        st.markdown(timeline_md(rows))
    if not running:
        runs.clear()
        if run:
            outcome(run)
            if st.button("Open this pair", type="primary"):
                st.session_state.update(sel=run.name, step="Tickets", live=None)
                st.rerun(scope="app")
        else:
            st.error("The run ended before it saved a feature. The log is below.")
            st.code(job["log"].read_text(encoding="utf-8")[-3000:])


def new_feature() -> None:
    st.title("New feature")
    st.markdown("Pick the part of click to extend. The factory proposes a feature there, checks click doesn't "
                "already have it, and writes two tickets that disagree on one rule. Then it proves the tests "
                "catch wrong solutions before anything ships.")
    busy = bool(st.session_state.get("live")) and st.session_state.live["proc"].poll() is None
    with st.form("new", border=False):
        family = st.selectbox("Area of click", FAMILIES,
                              format_func=lambda f: f"{f} · {shared.FAMILY_WORDS.get(f, f)}")
        c1, c2 = st.columns(2)
        c1.text_input("Repository", f"pallets/click @ {adapter_click.PIN.tag}", disabled=True)
        c2.text_input("Jira issue", placeholder="Not connected yet", disabled=True)
        go = st.form_submit_button("Generate a pair", type="primary", icon=":material/play_arrow:",
                                   disabled=not LIVE or busy)
    if not LIVE:
        st.caption("Live runs are off: this app replays recorded runs and calls no models. Start it with "
                   "`python -m factory ui --live` (API keys in `.env`) to run the pipeline here. "
                   "Pick any pair on the left to see a recorded run.")
    if go:
        _start(family)
    live_progress()


# ---- page ----------------------------------------------------------------------------------

all_runs = runs()
sel = rail(all_runs)
if sel is None or sel not in all_runs:
    new_feature()
else:
    run = all_runs[sel]
    st.title(title_of(run))
    st.caption(f"{DOT[run.status]} {run.status} · `{run.name}`")
    st.segmented_control("Step", STEPS, key="step", required=True, label_visibility="collapsed",
                         format_func=lambda s: f"{STEPS.index(s) + 1}  {s}")
    {"Request": step_request, "Tickets": step_tickets, "Generate": step_generate,
     "Evidence": step_evidence, "Ship": step_ship}[st.session_state.step](run)
