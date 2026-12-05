"""Hidden grader for one ticket. Written from the contract and ticket only.

test_new__R<n>__...: new behaviour, fails on click without the feature.
test_preserved__R<n>__...: existing behaviour, passes on click without the feature.
"""
import types

import click
from click.testing import CliRunner

DEMO_APP = '''import click

@click.command()
@click.option('--name', type=click.STRING, disallow_empty=True)
def cli(name):
    click.echo(f'Hello {name}')

if __name__ == '__main__':
    cli()'''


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
def test_new__R1__option_argument_accept_disallow_empty_parameter():
    # Verify that constructing Option and Argument with disallow_empty succeeds
    opt = click.Option(['--foo'], disallow_empty=True)
    arg = click.Argument(['bar'], disallow_empty=True)
    assert opt.disallow_empty is True
    assert arg.disallow_empty is True


def test_new__R2__empty_string_option_raises_bad_parameter():
    # Provide an empty string to an option with disallow_empty=True
    result = run(['--name', ''])
    assert result.exit_code != 0
    # The ticket leaves the exact wording open, but click validation errors set exit_code != 0.
    # We check that it fails validation and produces an error message mentioning invalid value or empty values.
    assert "Error:" in result.output


def test_new__R2__empty_string_argument_raises_bad_parameter():
    @click.command()
    @click.argument('val', type=click.STRING, disallow_empty=True)
    def arg_cli(val):
        click.echo(val)

    runner = CliRunner()
    result = runner.invoke(arg_cli, [''])
    assert result.exit_code != 0
    assert "Error:" in result.output


def test_new__R3__whitespace_only_string_is_valid():
    # Whitespace-only strings should be treated as valid non-empty inputs
    result = run(['--name', '   '])
    assert result.exit_code == 0
    assert 'Hello    ' in result.output


def test_preserved__R1_R2_R3__standard_options_without_disallow_empty_work():
    @click.command()
    @click.option('--name', type=click.STRING)
    def standard_cli(name):
        click.echo(f'Hello {name}')

    runner = CliRunner()
    result = runner.invoke(standard_cli, ['--name', ''])
    assert result.exit_code == 0
    assert 'Hello ' in result.output


# ---- pivot tests: expectations derived from the ticket ----
def test_new__R3__pivot_probe():
    outcome = run(['--name', '   '], env={}, input=None)
    assert (outcome.exit_code == 0), 'R3: command exits with success'
    assert (outcome.exception_type is None), 'R3: no uncaught exception was raised'
    assert ('Hello' in outcome.output), 'R3: output contains the greeting'
