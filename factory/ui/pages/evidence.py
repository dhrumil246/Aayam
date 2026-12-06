"""Evidence page: the static report (report/index.html, built by `python -m factory report`). Owner: Dhrumil."""
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT / "report" / "index.html"
HARBOR = ROOT / "report" / "harbor_validation.md"

tab_report, tab_harbor = st.tabs(["Evidence report", "Harbor validation"])
with tab_report:
    if REPORT.exists():
        st.iframe(REPORT, height=1100)  # our own generated file
    else:
        st.info("No report yet. Build it with `python -m factory report`, then reload this page.")
with tab_harbor:
    if HARBOR.exists():
        st.markdown(HARBOR.read_text(encoding="utf-8"))
    else:
        st.info("`report/harbor_validation.md` is missing.")
