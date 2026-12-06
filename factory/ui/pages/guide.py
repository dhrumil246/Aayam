"""How to use: what the factory does and the path through the app. Owner: Urja."""
from __future__ import annotations

import streamlit as st

from factory.ui import shared

if shared.KEY not in st.session_state:  # page opened on its own, without main.py
    shared.pair_picker()

st.title("How to use this app")
st.markdown(
    "**The factory in three lines**\n"
    "1. It takes one feature of a real repository (here, the `click` library) and writes **two tickets** "
    "that differ in exactly **one rule**.\n"
    "2. It builds a solution and a test suite (a *grader*) for each ticket, and throws the pair away if a "
    "test can't tell the right solution from the twin's.\n"
    "3. The pairs that survive ship as sealed tasks for training and testing coding AIs.")

st.divider()
st.subheader("Your path: four steps, about five minutes")
steps = [
    ("story", "📖", "1 · See the idea", "Scroll the story: one feature becomes twin tickets, and wrong "
     "solutions try to sneak past the tests."),
    ("try", "🧪", "2 · Try it yourself", "Pick a pair, type one command, and run it on both twins. "
     "The verdict says whether that command would catch a wrong solution."),
    ("demo", "🔬", "3 · Explore a pair in depth", "Read both tickets side by side, guess the pivot, see the "
     "grader improve (M1), and the blind-solver diagnosis."),
    ("evidence", "📊", "4 · Check the evidence", "Every pair, gate result, mutant kill rate and dollar spent, "
     "from the saved runs."),
]
for col, (url, icon, title, text) in zip(st.columns(4), steps):
    with col, st.container(border=True):
        st.markdown(f"**{title}**")
        st.caption(text)
        shared.page_link(url, "Open", icon)

st.divider()
st.subheader("Good to know")
st.markdown(
    "- **Pick the pair once** in the sidebar; every page uses it.\n"
    "- **Nothing here calls an AI model.** Commands run in Docker on saved patches, so results are "
    "repeatable. Docker Desktop must be running for *Try it* and the live parts of the demo.\n"
    "- **Commands** start with `cli`, the demo program, e.g. `cli --json --yaml`. No pipes or `;`: "
    "one command at a time.")
