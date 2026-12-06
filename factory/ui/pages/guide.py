"""Start here: the idea in one screen, a live example, and where to go next. Owner: Urja."""
from __future__ import annotations

import streamlit as st

from factory.ui import explain, shared

if shared.KEY not in st.session_state:  # page opened on its own, without main.py
    shared.pair_picker()
pair = shared.current_pair()

st.title("Twin-Ticket Task Factory")
st.markdown("##### Makes coding tasks for testing AI coding assistants, and proves each task's tests "
            "can't be fooled.")

st.subheader("The idea in three steps")
steps = [
    (":material/extension:", "1. One feature",
     "Take a real open-source library ([click](https://click.palletsprojects.com), for command-line programs) "
     "and a small new feature for it."),
    (":material/call_split:", "2. Two tickets, one different rule",
     "Write two tickets for that feature. They agree on everything except **one rule**: for example, "
     "“show an error” in one and “the last option wins” in the other."),
    (":material/verified:", "3. Tests that tell them apart",
     "Each ticket gets a correct solution and hidden tests. A pair is kept only if each ticket's tests "
     "**fail the other ticket's solution**. So an AI that skims the ticket and guesses gets caught."),
]
for col, (icon, head, text) in zip(st.columns(3), steps):
    with col, st.container(border=True, height="stretch"):
        st.markdown(f"### {icon}")
        st.markdown(f"**{head}**")
        st.markdown(text)

st.subheader("A real example")
st.caption("From the feature picked in the sidebar. Change it there to see another.")
for col, s in zip(st.columns(2), "AB"):
    req = pair.contracts[s].pivot()
    with col:
        st.markdown(f"**Ticket {s} says ({req.id})**")
        st.info(explain.plain_rule(req.text))

st.subheader("Where to go next")
paths = [
    ("try", ":material/play_circle:", "Try it yourself", "3 min",
     "Type one command and watch both solutions run. See for yourself whether a test can tell them apart."),
    ("story", ":material/auto_stories:", "The story", "2 min",
     "The whole idea as one animated scroll. It needs internet for the 3D scene."),
    ("evidence", ":material/fact_check:", "Evidence", "browse",
     "Every pair the factory tried, why most were rejected, and what it cost."),
]
for col, (url, icon, title, time, text) in zip(st.columns(3), paths):
    with col, st.container(border=True, height="stretch"):
        st.markdown(f"**{title}** · {time}")
        st.caption(text)
        shared.page_link(url, f"Open {title.lower()}", icon)

with st.expander("What you can do on each page, and where you type"):
    st.markdown(
        "| Page | What you do | Your input |\n|---|---|---|\n"
        "| **Sidebar** | Choose which feature to look at | *Feature to explore* (a menu) |\n"
        "| **Try it yourself** | Run one command on both solutions and read the verdict | an example menu, "
        "a command box (press Enter or *Run*), and an optional *Search* button |\n"
        "| **The story** | Scroll | none |\n"
        "| **Full demo** | Six tabs: tickets, gate results, a guess-the-result quiz, the grader before and "
        "after, a free-form test, the blind AI solver | a quiz answer, a command box, buttons |\n"
        "| **Evidence** | Read the report and the Harbor results | none |")

with st.expander("Words used in this app"):
    st.markdown(
        "- **Ticket**: a task description, like an issue a developer would get.\n"
        "- **Twin A / twin B**: the correct solution for ticket A and for ticket B.\n"
        "- **The rule that differs** (*pivot*): the one rule where the two tickets disagree.\n"
        "- **Grader**: the hidden tests that decide whether a solution is right.\n"
        "- **Held-out wrong patch**: a deliberately wrong solution, kept away from the factory, used to check "
        "that the grader really catches mistakes.\n"
        "- **Exit code**: the number a program returns. `0` means success, and `2` means click refused the "
        "command line.")

st.caption("Nothing here calls an AI model. Commands run on saved solutions in Docker, so every result can be "
           "repeated. Docker Desktop must be running for *Try it yourself* and the live parts of *Full demo*.")
