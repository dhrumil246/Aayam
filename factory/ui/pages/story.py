"""Story page: the project website (Heet's demo/web/index.html), read at run time. Owner: Dhrumil."""
from pathlib import Path

import streamlit as st

SITE = Path(__file__).resolve().parents[3] / "demo" / "web" / "index.html"
# The site's relative links point at files next to it on disk; inside the app they go to the pages.
LINKS = {
    'href="../../report/index.html"': 'href="/evidence" target="_blank"',
    'href="../../docs/design.html"': 'href="https://github.com/dhrumil246/Aayam/blob/main/docs/design.md" target="_blank"',
}

st.caption("The project in one scroll. The 3D scene loads three.js from a CDN, so it needs internet; "
           "every other page works offline.")
if SITE.exists():
    page = SITE.read_text(encoding="utf-8")
    for old, new in LINKS.items():
        page = page.replace(old, new)
    st.iframe(page, height=900)  # our own file
else:
    st.warning("`demo/web/index.html` is missing.")
