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
    option = click.Option(['--foo'], xor_group='group1')
    assert option is not None


def test_new__R2__multiple_xor_group_options_raise_usage_error():
    # R2: When multiple options belonging to the same xor_group are provided,
    # Click immediately aborts parsing and raises a usage error listing conflicting option names.
    result = run(['--foo', '--bar'])
    assert result.exit_code != 0
    assert '--foo' in result.output or '--bar' in result.output


def test_preserved__R1__standard_options_work_normally():
    @click.command()
    @click.option('--normal', is_flag=True)
    def simple_cli(normal):
        click.echo(f"normal={normal}")

    runner = CliRunner()
    result = runner.invoke(simple_cli, ['--normal'])
    assert result.exit_code == 0
    assert 'normal=True' in result.output


# ---- pivot tests: expectations derived from the ticket ----
def test_new__R2__pivot_probe():
    outcome = run(['--foo', '--bar'], env={}, input=None)
    assert (outcome.exit_code != 0), 'R2: non-zero exit code indicating a usage error'
    assert ('--foo' in outcome.output and '--bar' in outcome.output), 'R2: output lists both conflicting option names'
