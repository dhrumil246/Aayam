"""Each of Urja's pages loads offline; Try it runs without Docker here (the worker is faked)."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from factory import worker
from factory.schema import Outcome

PAGES = Path(__file__).resolve().parents[2] / "factory" / "ui" / "pages"
GOLDEN = "golden: conflict-format-flags"


def run(page: str) -> AppTest:
    at = AppTest.from_file(str(PAGES / page), default_timeout=30).run()
    assert not at.exception, at.exception
    return at


@pytest.fixture
def fake_docker(monkeypatch):
    """Twin A refuses the command line, twin B succeeds, as the real golden pair does."""
    calls = []

    def fresh_call(pin, patch, demo_app, inv):
        calls.append(inv.argv)
        a = patch.endswith("ref_A.patch")
        return Outcome(2, "Error: '--json' cannot be used together with '--yaml'.") if a else \
            Outcome(0, "fmt=yaml verbose=False")
    monkeypatch.setattr(worker, "fresh_call", fresh_call)
    return calls


def test_start_here_page():
    at = run("guide.py")
    assert at.title[0].value == "Twin-Ticket Task Factory"
    assert at.selectbox[0].label == "Feature to explore"
    assert "conflicts_with" in at.selectbox[0].format_func(GOLDEN)


def test_try_it_starts_on_the_disputed_case():
    at = run("try_it.py")
    assert at.text_input[0].value == "cli --json --yaml"
    assert not at.error
    assert any("Your result appears here" in c.value for c in at.caption)


def test_try_it_runs_and_shows_the_verdict(fake_docker):
    at = run("try_it.py")
    at.button[0].click().run()  # Run on both twins
    assert not at.exception, at.exception
    assert fake_docker == [["--json", "--yaml"], ["--json", "--yaml"]]
    assert "They behave differently" in at.success[0].value


def test_try_it_refuses_a_bad_command(fake_docker):
    at = run("try_it.py")
    at.text_input[0].input("cli --json | cat")
    at.button[0].click().run()
    assert "shell operator" in at.error[0].value
    assert fake_docker == []  # nothing ran


def test_try_it_own_command_box():
    at = run("try_it.py")
    at.selectbox(key=f"choice:{GOLDEN}").select("Write my own command").run()
    assert at.text_input[0].value == "cli "


def test_try_it_on_an_exported_pair():
    at = run("try_it.py")
    at.selectbox(key="pair_key").select("conflict-xor-group").run()
    assert not at.exception
    assert at.text_input[0].value == "cli --foo --bar"
    assert any("full list of possible inputs" in c.value for c in at.caption)


def test_full_demo_follows_the_app_picker():
    """Inside the app, demo/app.py uses the app-wide choice instead of a second "Pair" menu."""
    demo = Path(__file__).resolve().parents[2] / "demo" / "app.py"
    at = AppTest.from_file(str(demo), default_timeout=60)
    at.session_state["pair_key"] = "conflict-xor-group"
    at.run()
    assert not at.exception, at.exception
    assert not [s for s in at.selectbox if s.label == "Pair"]
    assert "status: accepted" in at.sidebar.caption[0].value
    assert len(at.dataframe) >= 1  # the gate matrix, from the package's saved gates


def test_full_demo_alone_keeps_its_own_menu():
    demo = Path(__file__).resolve().parents[2] / "demo" / "app.py"
    at = AppTest.from_file(str(demo), default_timeout=60).run()
    assert not at.exception, at.exception
    assert [s.label for s in at.selectbox] == ["Pair"]
