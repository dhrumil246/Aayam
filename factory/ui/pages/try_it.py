"""Try it yourself: run one command on both twins and see whether it tells them apart. Owner: Urja.

Runs the user's command on both twin references in Docker (no model calls), shows the
verdict first and the two outputs under it, and can search for the smallest difference itself.
Layout: the rule on the left, the command and its result on the right, so input and answer sit
together and a first-time visitor never scrolls between them.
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
BOX = ("font-family:monospace;font-size:0.88em;padding:0.6em;border:1px solid rgba(128,128,128,.35);"
       "border-radius:6px;white-space:pre-wrap;word-break:break-word")

if shared.KEY not in st.session_state:  # page opened on its own, without main.py
    shared.pair_picker()
pair = shared.current_pair()
name = st.session_state[shared.KEY]


@st.cache_data(show_spinner="Running your command on both solutions in Docker…")
def run_both(pair_name: str, argv: tuple[str, ...]) -> dict[str, dict]:
    p = shared.load_pair(pair_name)
    return {s: dataclasses.asdict(worker.fresh_call(p.pin, p.references[s].path, p.contracts[s].demo_app,
                                                    Invocation(list(argv)))) for s in "AB"}


def output_box(side: str, o: dict, only: set[str]) -> None:
    st.markdown(f"**Twin {side}** · exit code `{o['exit_code']}`  \n"
                f"<small>{explain.exit_meaning(o['exit_code'])}</small>", unsafe_allow_html=True)
    lines = o["output"].splitlines() or ["(no output)"]
    body = "<br>".join(f"<mark>{html.escape(l)}</mark>" if l in only else html.escape(l) for l in lines)
    st.markdown(f"<div style='{BOX}'>{body}</div>", unsafe_allow_html=True)


def verdict(out: dict[str, dict]) -> None:
    a, b = out["A"], out["B"]
    if (a["exit_code"], a.get("exception_type")) != (b["exit_code"], b.get("exception_type")):
        st.success(f"**They behave differently.** Twin A exits `{a['exit_code']}` and twin B exits "
                   f"`{b['exit_code']}`. A test that runs this command tells the two tickets apart, so a "
                   "solution built from the wrong ticket fails it.", icon=":material/check_circle:")
    elif a["output"] != b["output"]:
        st.info("**Same exit code, different output** (highlighted below). A test that checks the message "
                "text catches the wrong solution here; one that checks only the exit code doesn't.",
                icon=":material/info:")
    else:
        st.warning("**They behave the same.** This command can't catch a solution built from the wrong "
                   "ticket. Try the disputed case, or let the factory search for one (below).",
                   icon=":material/remove:")


def use_command(cmd: str) -> None:
    st.session_state[f"choice:{name}"] = OWN
    st.session_state[f"cmd:{name}:{OWN}"] = cmd


st.title("Try it yourself")
st.markdown("Two tickets ask for the same feature but disagree on **one rule**. Each has a correct "
            "solution: **twin A** and **twin B**. Run a command on both. **If they behave differently, a test "
            "with that command can tell which ticket a solution followed.**")
st.caption(f"click {pair.pin.tag} · runs offline in Docker · no AI model is called")

left, right = st.columns([5, 7], gap="large")

with left:
    st.subheader("① The rule that differs")
    new = [k for o in explain.program_options(pair.contracts["A"].demo_app) for k in o.new]
    if new:
        st.markdown(f"New setting being added to click: `{new[0]}`")
    for s in "AB":
        req = pair.contracts[s].pivot()
        st.markdown(f"**Ticket {s}** ({req.id})")
        st.info(explain.plain_rule(req.text))
    st.caption("Every other rule in the two tickets is the same.")

    options = explain.program_options(pair.contracts["A"].demo_app)
    with st.expander(f"The program you're testing: `{PROG}`"):
        st.markdown(f"`{PROG}` is a tiny program built with click that uses the new setting. You type `{PROG}` "
                    "and then options, like a terminal command.")
        st.dataframe([{"option": " / ".join(o.flags), "type": o.kind, "what it does": o.help or "–",
                       "new setting": ", ".join(f"{k}={v}" for k, v in o.new.items()) or "–"}
                      for o in options], hide_index=True, width="stretch")
        if st.toggle("Show its source code", key=f"src:{name}"):
            st.code(pair.contracts["A"].demo_app, language="python")

with right:
    st.subheader("② Run a command on both")
    ready = {e.label: e for e in explain.examples(pair, PROG)}
    choice = st.selectbox("Start from an example", [*ready, OWN], key=f"choice:{name}")
    st.caption(f"**What this tests:** {ready[choice].why}" if choice in ready else
               f"Type `{PROG}` and then any options from *The program you're testing* (left).")
    with st.form(f"run:{name}", border=False, enter_to_submit=True):
        text = st.text_input("Command (press Enter to run)",
                             value=ready[choice].command if choice in ready else f"{PROG} ",
                             key=f"cmd:{name}:{choice}")
        submitted = st.form_submit_button("Run on both twins", type="primary", icon=":material/play_arrow:")
    if submitted:
        argv, error = check_invocation(text, PROG)
        if error:
            st.error(error, icon=":material/error:")
        else:
            st.session_state[f"ran:{name}"] = tuple(argv)

    ran = st.session_state.get(f"ran:{name}")
    out = None
    if ran is not None:
        try:
            out = run_both(name, ran)
        except Exception as e:  # Docker missing or not started
            st.error(f"Couldn't run in Docker: {e}. Start Docker Desktop and try again.")

    st.subheader("③ Result")
    if out is None:
        st.caption("Your result appears here: first the verdict, then what each twin printed.")
    else:
        st.caption(f"You ran `{PROG} {shlex.join(ran)}`")
        verdict(out)
        a, b = (out[s]["output"].splitlines() for s in "AB")
        for col, s, only in zip(st.columns(2), "AB", (set(a) - set(b), set(b) - set(a))):
            with col:
                output_box(s, out[s], only)
        if out["A"]["output"] != out["B"]["output"]:
            with st.expander("Show the difference line by line"):
                st.code("\n".join(difflib.unified_diff(a, b, "twin A", "twin B", lineterm="")), language="diff")

    with st.expander("Stuck? Let the factory find a command that tells them apart"):
        c = pair.contracts["A"]
        if not c.grammar:
            st.caption("The automatic search needs the pair's full list of possible inputs, which exported "
                       "packages don't keep. Pick the example feature (marked “example”) in the sidebar to try it.")
        elif st.button("Search", icon=":material/search:"):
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
            st.success(f"Smallest command found: `{PROG} {hit}`")
            st.button("Use this command", on_click=use_command, args=(f"{PROG} {hit}",))
