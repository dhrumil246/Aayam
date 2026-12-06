"""One app for the factory: Story, How to use, Try it, Full demo, Evidence. Owner: Dhrumil.

Run: `python -m factory ui` (sets FACTORY_OFFLINE=1, port 8501). The old entry points
(demo/web/index.html, report/index.html, demo/run_demo.sh) keep working; this app only embeds
or runs them. Only this file calls st.set_page_config and builds st.navigation (D-7).
"""
from __future__ import annotations

import runpy
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
PAGES = Path(__file__).with_name("pages")

st.set_page_config(page_title="Twin-Ticket Task Factory", layout="wide")

try:
    from factory.ui import shared
except ImportError:  # Urja's shared.py isn't pushed yet; the pages work without the picker
    shared = None
else:
    shared.pair_picker()


def full_demo() -> None:
    """Heet's demo/app.py, unchanged. A path outside factory/ui can't be an st.Page, a callable can."""
    runpy.run_path(str(ROOT / "demo" / "app.py"), run_name="__main__")


def _file_page(name: str, title: str, url_path: str, **kw) -> st.Page | None:
    path = PAGES / name
    return st.Page(str(path), title=title, url_path=url_path, **kw) if path.exists() else None


pages = [
    _file_page("story.py", "Story", "story", default=True),
    _file_page("guide.py", "How to use", "guide"),  # Urja
    _file_page("try_it.py", "Try it", "try"),       # Urja
    st.Page(full_demo, title="Full demo", url_path="demo"),
    _file_page("evidence.py", "Evidence", "evidence"),
]
st.navigation([p for p in pages if p is not None]).run()
