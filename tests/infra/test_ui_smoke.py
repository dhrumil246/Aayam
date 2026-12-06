"""The one-page app loads and every page renders with no exception (offline, no Docker)."""
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

MAIN = Path(__file__).resolve().parents[2] / "factory" / "ui" / "main.py"
FILE_PAGES = ["pages/factory.py", "pages/story.py", "pages/guide.py", "pages/try_it.py", "pages/evidence.py"]


def _app(monkeypatch) -> AppTest:
    monkeypatch.setenv("FACTORY_OFFLINE", "1")
    return AppTest.from_file(str(MAIN), default_timeout=60)


def test_app_opens_on_the_default_page(monkeypatch):
    at = _app(monkeypatch).run()
    assert not at.exception


@pytest.mark.parametrize("page", FILE_PAGES)
def test_each_page_renders(monkeypatch, page):
    if not (MAIN.parent / page).exists():
        pytest.skip(f"{page} not written yet")
    at = _app(monkeypatch).run()
    at.switch_page(page).run()
    assert not at.exception, at.exception


@pytest.mark.parametrize("step", ["Request", "Tickets", "Generate", "Evidence", "Ship"])
def test_each_factory_step_renders(monkeypatch, step):
    """Every step of the Factory page on the first saved run (or the New feature screen without runs/)."""
    at = _app(monkeypatch)
    at.session_state["step"] = step
    at.run()
    assert not at.exception, at.exception


def test_full_demo_page_renders(monkeypatch):
    """main.py registers Heet's demo/app.py as a callable page, which AppTest can't switch to,
    so render the file itself: it is exactly what the page runs."""
    monkeypatch.setenv("FACTORY_OFFLINE", "1")
    at = AppTest.from_file(str(MAIN.parents[2] / "demo" / "app.py"), default_timeout=60).run()
    assert not at.exception, at.exception
    assert len(at.tabs) == 6
