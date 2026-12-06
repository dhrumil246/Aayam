"""Try it: a guided "break the grader" in four steps. Owner: Urja.

Runs the user's command on both twin references in Docker (no model calls),
shows where they differ, and can search for the smallest difference itself.
"""
from __future__ import annotations

import dataclasses
import difflib
import html
import shlex

import streamlit as st

from factory import worker
from factory.schema import Invocation
from factory.ui import explain, shared
from factory.ui.inputs import check_invocation
from factory.validate import search

PROG = "cli"
OWN = "Write my own command"

if shared.KEY not in st.session_state:  # page opened on its own, without main.py
    shared.pair_picker()
pair = shared.current_pair()
name = st.session_state[shared.KEY]


@st.cache_data(show_spinner="Running your command on both twins in Docker…")
def run_both(pair_name: str, argv: tuple[str, ...]) -> dict[str, dict]:
    p = shared.load_pair(pair_name)
    return {s: dataclasses.asdict(worker.fresh_call(p.pin, p.references[s].path, p.contracts[s].demo_app,
                                                    Invocation(list(argv)))) for s in "AB"}


def step_bar(done: int) -> None:
    labels = ["Read the twin rule", "Pick a command", "Run on both twins", "Verdict"]
    for col, (i, label) in zip(st.columns(4), enumerate(labels, 1)):
        mark = "✅" if i <= done else ("👉" if i == done + 1 else "⚪")
        col.markdown(f"{mark} **{i}. {label}**")
    st.progress(done / 4)


def outputs_side_by_side(out: dict[str, dict]) -> None:
    a, b = (out[s]["output"].splitlines() for s in "AB")
    only = {"A": set(a) - set(b), "B": set(b) - set(a)}
    for col, s in zip(st.columns(2), "AB"):
        o = out[s]
        with col:
            st.markdown(f"**Twin {s}** · exit code `{o['exit_code']}` ({explain.exit_meaning(o['exit_code'])})"
                        + (f" · `{o['exception_type']}`" if o.get("exception_type") else ""))
            lines = o["output"].splitlines() or ["(no output)"]
            body = "<br>".join(f"<mark>{html.escape(l)}</mark>" if l in only[s] else html.escape(l) for l in lines)
            st.markdown(f"<div style='font-family:monospace;font-size:0.9em;padding:0.6em;"
                        f"border:1px solid #ddd;border-radius:6px'>{body}</div>", unsafe_allow_html=True)


def verdict(out: dict[str, dict]) -> None:
    a, b = out["A"], out["B"]
    if (a["exit_code"], a.get("exception_type")) != (b["exit_code"], b.get("exception_type")):
        st.success(f"**The twins disagree.** Twin A exits `{a['exit_code']}`, twin B exits `{b['exit_code']}`. "
                   "A grader that checks this command tells the two tickets apart, so a solution "
                   "built from the wrong ticket fails here.")
    elif a["output"] != b["output"]:
        st.info("**Same exit code, different output** (highlighted). A grader that checks the "
                "message text catches the wrong twin here; one that only checks the exit code does not.")
    else:
        st.warning("**The twins behave the same here.** This command can't catch a solution built from "
                   "the wrong ticket. Try the pivot rule's case, or let the factory search for one below.")


def use_command(cmd: str) -> None:
    st.session_state[f"choice:{name}"] = OWN
    st.session_state[f"cmd:{name}:{OWN}"] = cmd


st.title("Try it: break the grader")
st.caption(f"Pair: **{name}** · click {pair.pin.tag}. Everything runs offline in Docker; no model is called.")
with st.container(border=True):
    st.markdown(
        "**What you're doing here.** Two tickets ask for the same new feature in "
        "[click](https://click.palletsprojects.com), a Python library for building command-line programs. The "
        "tickets differ in **one rule**. The factory built a correct solution for each ticket: **twin A** and "
        "**twin B**.\n\n"
        "You type one command for a tiny program that uses the feature, and it runs on both twins. If the twins "
        "behave **differently**, a test with that command can tell which ticket a solution followed. That's what "
        "makes a grader trustworthy. If they behave the **same**, that command can't catch a solution built from "
        "the wrong ticket.")
bar = st.container()

# Step 1: the one rule that differs
st.subheader("1 · The one rule that differs")
if title := explain.ticket_title(pair.tickets["A"]):
    st.markdown(f"**The feature:** {explain.plain_rule(title)}")
for col, s in zip(st.columns(2), "AB"):
    req = pair.contracts[s].pivot()
    col.markdown(f"**Ticket {s}, {req.id}**")
    col.info(explain.plain_rule(req.text))
st.caption("Every other rule in the two tickets is the same. A good test must notice this one difference.")

options = explain.program_options(pair.contracts["A"].demo_app)
with st.expander(f"The program you're testing: `{PROG}`, with {len(options)} option(s)", expanded=True):
    st.markdown(f"`{PROG}` is a tiny program built with click that uses the new feature. You run it by typing "
                f"`{PROG}` followed by options, like a terminal command.")
    st.dataframe([{"option": " / ".join(o.flags), "what it is": o.kind, "description": o.help or "–",
                   "new feature settings": ", ".join(f"{k}={v}" for k, v in o.new.items()) or "–"}
                  for o in options], hide_index=True, width="stretch")
    st.caption("“New feature settings” are the parts plain click doesn't have yet. The twins implement them.")
    if st.toggle("Show the program's source code", key=f"src:{name}"):
        st.code(pair.contracts["A"].demo_app, language="python")

# Step 2: pick and check a command
st.subheader("2 · Pick a command")
ready = {e.label: e for e in explain.examples(pair, PROG)}
choice = st.selectbox("Start from an example, or write your own", [*ready, OWN], key=f"choice:{name}")
if choice in ready:
    st.caption(f"**What this tests:** {ready[choice].why}")
else:
    st.caption(f"Type `{PROG}` and then any options from the table above. Try mixing the disputed case with "
               "other options to see what changes.")
text = st.text_input("Command", value=ready[choice].command if choice in ready else f"{PROG} ",
                     key=f"cmd:{name}:{choice}",
                     help=f"One `{PROG}` command with its options, as you would type it in a terminal.")
argv, error = check_invocation(text, PROG)
if error:
    st.error(error)
else:
    st.caption(f"Arguments passed to the program: `{argv}`")

# Step 3: run
st.subheader("3 · Run it on both twins")
ran = st.session_state.get(f"ran:{name}")
if st.button("Run on both twins", type="primary", disabled=argv is None):
    st.session_state[f"ran:{name}"] = ran = tuple(argv)
out = None
if ran is not None:
    try:
        out = run_both(name, ran)
    except Exception as e:  # Docker missing or not started
        st.error(f"Couldn't run in Docker: {e}. Start Docker Desktop and try again.")
    else:
        st.caption(f"Ran: `{PROG} {shlex.join(ran)}`")
        outputs_side_by_side(out)

# Step 4: verdict and automatic search
st.subheader("4 · Verdict")
if out is None:
    st.caption("Run a command to see whether it tells the twins apart.")
else:
    verdict(out)
with bar:
    step_bar(1 + (argv is not None) + (out is not None) * 2)

if out is not None and out["A"]["output"] != out["B"]["output"]:
    with st.expander("Show the output difference as a diff"):
        st.code("\n".join(difflib.unified_diff(out["A"]["output"].splitlines(), out["B"]["output"].splitlines(),
                                               "twin A", "twin B", lineterm="")), language="diff")

with st.expander("Stuck? Let the factory find the smallest command that tells the twins apart"):
    c = pair.contracts["A"]
    if not c.grammar:
        st.caption("Automatic search needs the pair's full input grammar, which exported packages don't keep. "
                   "Pick the golden pair in the sidebar to try it.")
    elif st.button("Search for a difference"):
        with st.spinner("Trying many commands, then shrinking the first difference…"):
            try:
                found = search.diff_search(pair.pin, pair.references["A"].path, pair.references["B"].path,
                                           c.demo_app, c.grammar)
            except Exception as e:
                found = None
                st.error(f"Couldn't search in Docker: {e}")
        if found is not None:
            st.session_state[f"found:{name}"] = (shlex.join(found[0].invocation.argv) if found else "")
    hit = st.session_state.get(f"found:{name}")
    if hit == "":
        st.warning("No difference found within the search budget (that doesn't prove there is none).")
    elif hit is not None:
        st.success(f"Smallest case found: `{PROG} {hit}`")
        st.button("Use this command", on_click=use_command, args=(f"{PROG} {hit}",))
