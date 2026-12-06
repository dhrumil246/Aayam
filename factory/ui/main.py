"""One app for the factory. Owner: Dhrumil (navigation regrouped by Urja, 6 Dec, see M-20261206-urja-11).

Run: `python -m factory ui` (sets FACTORY_OFFLINE=1, port 8501). The old entry points
(demo/web/index.html, report/index.html, demo/run_demo.sh) keep working; this app only embeds
or runs them. Only this file calls st.set_page_config and builds st.navigation (D-7).

A visitor lands on "Factory": the engineer's flow (Request, Tickets, Generate, Evidence, Ship)
with every saved run in the left rail. The older pages sit under "More" in the top bar.
"""
from __future__ import annotations

import runpy
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
PAGES = Path(__file__).with_name("pages")

st.set_page_config(page_title="Twin-Ticket Task Factory", page_icon=":material/compare_arrows:", layout="wide")

try:
    from factory.ui import shared
except ImportError:  # the pages still work without the shared pair picker
    shared = None


def full_demo() -> None:
    """Heet's demo/app.py, unchanged. A path outside factory/ui can't be an st.Page, a callable can."""
    runpy.run_path(str(ROOT / "demo" / "app.py"), run_name="__main__")


def _file_page(name: str, title: str, url_path: str, **kw) -> st.Page | None:
    path = PAGES / name
    return st.Page(str(path), title=title, url_path=url_path, **kw) if path.exists() else None


sections = {
    "Factory": [_file_page("factory.py", "Factory", "factory", icon=":material/factory:", default=True)],
    "More": [
        _file_page("guide.py", "Start here", "guide", icon=":material/home:"),
        _file_page("try_it.py", "Try it yourself", "try", icon=":material/play_circle:"),
        _file_page("story.py", "The story (2 min)", "story", icon=":material/auto_stories:"),
        st.Page(full_demo, title="Full demo", url_path="demo", icon=":material/dashboard:"),
        _file_page("evidence.py", "Evidence", "evidence", icon=":material/fact_check:"),
    ],
}
sections = {k: [p for p in v if p is not None] for k, v in sections.items()}
if shared is not None:
    shared.register_pages([p for v in sections.values() for p in v])
nav = st.navigation({k: v for k, v in sections.items() if v}, position="top")
if shared is not None and nav.title != "Factory":  # the factory page has its own rail of runs
    shared.pair_picker()
nav.run()
