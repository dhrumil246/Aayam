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
    # Verify that click.Option accepts the max_count parameter without raising an error
    opt = click.Option(['-v', '--verbose'], count=True, max_count=3)
    assert opt.max_count == 3


def test_new__R2__exceeding_max_count_raises_usage_error():
    # Verify that exceeding max_count for a count option aborts with non-zero exit code
    result = run(['-v', '-v', '-v'])
    assert result.exit_code != 0


def test_new__R2__exceeding_max_count_multiple_option():
    # Verify max_count works with multiple=True options as well
    @click.command()
    @click.option('--item', multiple=True, max_count=2)
    def custom_cli(item):
        pass

    runner = CliRunner()
    result = runner.invoke(custom_cli, ['--item', 'a', '--item', 'b', '--item', 'c'])
    assert result.exit_code != 0


def test_preserved__R1_R2__standard_options_unaffected():
    # Verify that standard options without max_count continue to work correctly
    @click.command()
    @click.option('-n', '--name', default='World')
    def preserved_cli(name):
        click.echo(f'Hello {name}')

    runner = CliRunner()
    result = runner.invoke(preserved_cli, ['-n', 'Click'])
    assert result.exit_code == 0
    assert 'Hello Click' in result.output


# ---- pivot tests: expectations derived from the ticket ----
def test_new__R2__pivot_probe():
    outcome = run(['-v', '-v', '-v'], env={}, input=None)
    assert (outcome.exit_code != 0), 'R2: the command exits with a nonâ€‘zero status'
    assert (outcome.exception_type is None), 'R2: no uncaught exception is reported'
    assert ('too many' in outcome.output.lower()), 'R2: the error message mentions that the option was provided too many times'
    assert ('-v' in outcome.output), 'R2: the error message references the offending option'
