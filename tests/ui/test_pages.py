"""Each of Urja's pages loads offline and runs without Docker until a button is pressed."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

PAGES = Path(__file__).resolve().parents[2] / "factory" / "ui" / "pages"


def run(page: str) -> AppTest:
    at = AppTest.from_file(str(PAGES / page), default_timeout=30).run()
    assert not at.exception, at.exception
    return at


def test_guide_page():
    at = run("guide.py")
    assert at.title[0].value == "How to use this app"
    assert at.selectbox[0].label == "Pair"


def test_try_it_starts_on_the_pivot_case():
    at = run("try_it.py")
    assert at.text_input[0].value == "cli --json --yaml"
    assert not at.button[0].disabled  # Run on both twins
    assert not at.error


def test_try_it_blocks_a_bad_command():
    at = run("try_it.py")
    at.text_input[0].input("cli --json | cat").run()
    assert "shell operator" in at.error[0].value
    assert at.button[0].disabled


def test_try_it_own_command_box():
    at = run("try_it.py")
    at.selectbox(key="choice:golden: conflict-format-flags").select("Write my own command").run()
    assert at.text_input[0].value == "cli "


def test_try_it_on_an_exported_pair():
    at = run("try_it.py")
    at.selectbox(key="pair_key").select("conflict-xor-group").run()
    assert not at.exception
    assert at.text_input[0].value == "cli --foo --bar"
    assert any("full input grammar" in c.value for c in at.caption)
