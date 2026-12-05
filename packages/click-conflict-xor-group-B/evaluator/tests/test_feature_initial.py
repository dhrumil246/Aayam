"""Hidden grader for one ticket. Written from the contract and ticket only.

test_new__R<n>__...: new behaviour, fails on click without the feature.
test_preserved__R<n>__...: existing behaviour, passes on click without the feature.
"""
import types

import click
from click.testing import CliRunner

DEMO_APP = '''import click

@click.command()
@click.option('--foo', xor_group='group1', is_flag=True)
@click.option('--bar', xor_group='group1', is_flag=True)
def cli(foo, bar):
    click.echo(f'foo={foo} bar={bar}')

if __name__ == '__main__':
    cli()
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
def test_new__R1__option_accepts_xor_group_parameter():
    # R1: The Option class accepts a new xor_group string parameter
    option = click.Option(['--opt'], xor_group='my_pool')
    assert option is not None


def test_new__R2__rightmost_wins_resolution():
    # R2: When multiple options in the same xor_group are provided,
    # the rightmost (last-specified) option is kept and preceding ones are silently discarded.
    result = run(['--foo', '--bar'])
    assert result.exit_code == 0
    assert 'foo=False bar=True' in result.output

    result2 = run(['--bar', '--foo'])
    assert result2.exit_code == 0
    assert 'foo=True bar=False' in result2.output


def test_preserved__R1__standard_options_work_without_xor_group():
    # Preserved behavior: standard click options function correctly without xor_group
    @click.command()
    @click.option('--name')
    def standard_cli(name):
        click.echo(f"name={name}")

    runner = CliRunner()
    result = runner.invoke(standard_cli, ['--name', 'test'])
    assert result.exit_code == 0
    assert 'name=test' in result.output


# ---- pivot tests: expectations derived from the ticket ----
def test_new__R2__pivot_probe():
    outcome = run(['--foo', '--bar'], env={}, input=None)
    assert (outcome.exit_code == 0), 'R2: exit code is zero indicating success'
    assert ('foo=False' in outcome.output and 'bar=True' in outcome.output), 'R2: output shows foo is False and bar is True'
