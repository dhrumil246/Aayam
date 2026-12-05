"""Hidden grader for one ticket. Written from the contract and ticket only.

test_new__R<n>__...: new behaviour, fails on click without the feature.
test_preserved__R<n>__...: existing behaviour, passes on click without the feature.
"""
import types

import click
from click.testing import CliRunner

DEMO_APP = '''import click

@click.command()
@click.option('-v', '--verbose', count=True, max_count=2, help='Verbosity level.')
def cli(verbose):
    click.echo(f'Verbose: {verbose}')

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
def test_new__R1__option_accepts_max_count_parameter():
    # R1: Option accepts a 'max_count' parameter.
    # We construct an Option using max_count=3 and verify no TypeError is raised.
    option = click.Option(['-c', '--count'], count=True, max_count=3)
    assert option.max_count == 3


def test_new__R2__max_count_caps_repeating_option_silently():
    # R2: When user exceeds 'max_count', Click silently caps the accumulated value
    # at the 'max_count' threshold rather than raising an error.
    # DEMO_APP has max_count=2 for -v/--verbose. Passing -vvvv should result in 2.
    result = run(['-v', '-v', '-v', '-v'])
    assert result.exit_code == 0
    assert 'Verbose: 2' in result.output


def test_preserved__R1_R2__standard_count_option_works_without_max_count():
    # Preserved behavior: standard count option without max_count functions normally.
    @click.command()
    @click.option('-v', '--verbose', count=True)
    def standard_cli(verbose):
        click.echo(f"Verbose: {verbose}")

    runner = CliRunner()
    result = runner.invoke(standard_cli, ['-v', '-v', '-v'])
    assert result.exit_code == 0
    assert 'Verbose: 3' in result.output


# ---- pivot tests: expectations derived from the ticket ----
def test_new__R2__pivot_probe():
    outcome = run(['-v', '-v', '-v'], env={}, input=None)
    assert (outcome.exit_code == 0), 'R2: command exits successfully'
    assert (outcome.exception_type is None), 'R2: no uncaught exception'
    assert ('Verbose: 2' in outcome.output), 'R2: verbose count is capped at the max_count value'
