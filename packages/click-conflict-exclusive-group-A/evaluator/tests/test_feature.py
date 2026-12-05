"""Hidden grader for one ticket. Written from the contract and ticket only.

test_new__R<n>__...: new behaviour, fails on click without the feature.
test_preserved__R<n>__...: existing behaviour, passes on click without the feature.
"""
import types

import click
from click.testing import CliRunner

DEMO_APP = '''import click

@click.command()
@click.option('--foo', is_flag=True, exclusive=['bar', 'baz'])
@click.option('--bar', is_flag=True)
@click.option('--baz', is_flag=True)
def cli(foo, bar, baz):
    click.echo(f'foo={foo} bar={bar} baz={baz}')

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
def test_new__R1__option_accepts_exclusive_parameter():
    # R1: The click.Option class accepts an 'exclusive' parameter taking a list of other option names
    opt = click.Option(['--foo'], exclusive=['bar'])
    assert opt is not None


def test_new__R2_R3_R4__exclusive_options_raise_usage_error_when_provided_together():
    # R2, R3, R4: When multiple mutually exclusive options are provided, raise UsageError naming competing flags.
    result = run(['--foo', '--bar'])
    assert result.exit_code != 0
    assert '--foo' in result.output
    assert '--bar' in result.output


def test_preserved__R1_R2_R3_R4__standard_options_work_without_exclusive():
    # Ensure standard click.Option behavior without 'exclusive' remains intact.
    @click.command()
    @click.option('--alpha')
    @click.option('--beta')
    def standard_cli(alpha, beta):
        click.echo(f"alpha={alpha} beta={beta}")

    runner = CliRunner()
    result = runner.invoke(standard_cli, ['--alpha', '1', '--beta', '2'])
    assert result.exit_code == 0
    assert 'alpha=1' in result.output
    assert 'beta=2' in result.output


# ---- pivot tests: expectations derived from the ticket ----
def test_new__R4__pivot_probe():
    outcome = run(['--foo', '--bar'], env={}, input=None)
    assert (outcome.exit_code != 0), 'R4: raises a usage error for mutually exclusive options'
    assert ('--foo' in outcome.output), 'R4: the error names the competing foo option'
    assert ('--bar' in outcome.output), 'R4: the error names the competing bar option'
