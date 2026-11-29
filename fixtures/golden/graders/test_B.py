"""Hidden grader for one ticket. Written from the contract and ticket only.

test_new__R<n>__...: new behaviour, fails on click without the feature.
test_preserved__R<n>__...: existing behaviour, passes on click without the feature.
"""
import types

import click
from click.testing import CliRunner

DEMO_APP = '''import click


@click.command()
@click.option("--json", "fmt", flag_value="json", conflicts_with=["--yaml"], help="Output JSON.")
@click.option("--yaml", "fmt", flag_value="yaml", conflicts_with=["--json"], help="Output YAML.")
@click.option("--verbose", is_flag=True, help="Verbose output.")
def cli(fmt, verbose):
    click.echo(f"fmt={fmt} verbose={verbose}")
'''


def load_cli():
    """Build the demo app. On click without the feature this raises (missing API)."""
    ns = {"__name__": "demo_app"}
    exec(compile(DEMO_APP, "demo_app.py", "exec"), ns)
    return ns["cli"]


def run(argv, env=None, input=None):
    """Invoke the demo app; return an outcome with exit_code, output, exception_type."""
    result = CliRunner().invoke(load_cli(), argv, env=env or None, input=input)
    exc = result.exception
    return types.SimpleNamespace(
        exit_code=result.exit_code,
        output=result.output,
        exception_type=None if exc is None or isinstance(exc, SystemExit) else type(exc).__name__,
    )


# ---- tests written from the contract and ticket ----
# The demo app without conflicts_with. Works on any click, so it is the
# baseline for "behaves identically" (R2) and for preserved tests.
PLAIN_APP = DEMO_APP.replace(', conflicts_with=["--yaml"]', "").replace(', conflicts_with=["--json"]', "")


def run_plain(argv):
    ns = {"__name__": "plain_app"}
    exec(compile(PLAIN_APP, "plain_app.py", "exec"), ns)
    result = CliRunner().invoke(ns["cli"], argv)
    return result.exit_code, result.output


def test_preserved__R1__option_without_conflicts_with_still_works():
    assert click.Option(["--a"]).name == "a"
    assert run_plain(["--json"]) == (0, "fmt=json verbose=False\n")


def test_preserved__R2__single_flag_value_option():
    assert run_plain(["--yaml"]) == (0, "fmt=yaml verbose=False\n")
    assert run_plain([]) == (0, "fmt=None verbose=False\n")


def test_preserved__R3__other_flags_combine_freely():
    assert run_plain(["--json", "--verbose"]) == (0, "fmt=json verbose=True\n")


def test_new__R1__option_accepts_conflicts_with():
    assert click.Option(["--a"], conflicts_with=["--b"]).name == "a"
    assert click.Option(["--a"], conflicts_with=["b"]).name == "a"
    assert click.Option(["--a"], conflicts_with=None).name == "a"
    assert click.Option(["--a"], conflicts_with=("--b", "--c")).name == "a"


def test_new__R1__decorator_accepts_conflicts_with():
    @click.command()
    @click.option("--a", is_flag=True, conflicts_with=["--b"])
    @click.option("--b", is_flag=True)
    def cmd(a, b):
        click.echo(f"a={a} b={b}")

    result = CliRunner().invoke(cmd, ["--a"])
    assert result.exit_code == 0 and "a=True b=False" in result.output


def test_new__R2__single_conflicting_option_behaves_as_before():
    for argv in (["--json"], ["--yaml"], []):
        outcome = run(argv)
        assert (outcome.exit_code, outcome.output) == run_plain(argv), argv
        assert outcome.exception_type is None


def test_new__R3__unlisted_option_combines_with_each_conflicting_option():
    for argv in (["--json", "--verbose"], ["--verbose", "--yaml"]):
        outcome = run(argv)
        assert (outcome.exit_code, outcome.output) == run_plain(argv), argv



def test_new__R4__last_conflicting_option_wins():
    cases = {("--json", "--yaml"): "fmt=yaml", ("--yaml", "--json"): "fmt=json",
             ("--json", "--yaml", "--json"): "fmt=json"}
    for argv, expected in cases.items():
        outcome = run(list(argv))
        assert outcome.exit_code == 0, argv
        assert expected in outcome.output, argv


def test_new__R3_R4__last_wins_with_unlisted_option_in_between():
    outcome = run(["--yaml", "--verbose", "--json"])
    assert outcome.exit_code == 0
    assert "fmt=json" in outcome.output and "verbose=True" in outcome.output


# R1 allows conflicts_with to list parameter names, not only flags. The demo
# app above only uses flags, so this small app declares them by name.
NAMED_APP = """import click


@click.command()
@click.option("--json", "as_json", is_flag=True, conflicts_with=["as_yaml"])
@click.option("--yaml", "as_yaml", is_flag=True, conflicts_with=["as_json"])
def cli(as_json, as_yaml):
    click.echo(f"json={as_json} yaml={as_yaml}")
"""


def run_named(argv):
    ns = {"__name__": "named_app"}
    exec(compile(NAMED_APP, "named_app.py", "exec"), ns)
    return CliRunner().invoke(ns["cli"], argv)


def test_new__R1_R4__conflict_declared_by_parameter_name_last_wins():
    cases = {("--json", "--yaml"): "json=False yaml=True", ("--yaml", "--json"): "json=True yaml=False"}
    for argv, expected in cases.items():
        result = run_named(list(argv))
        assert result.exit_code == 0, argv
        assert expected in result.output, argv


# ---- pivot tests: expectations derived from the ticket ----
def test_new__R4__pivot_probe():
    outcome = run(['--json', '--yaml'], env={}, input=None)
    assert (outcome.exit_code == 0), 'R4: no error'
    assert ('fmt=yaml' in outcome.output), 'R4: the last option wins'
