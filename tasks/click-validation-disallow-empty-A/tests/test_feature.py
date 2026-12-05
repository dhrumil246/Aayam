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
def test_new__R1__option_accepts_disallow_empty_parameter():
    @click.command()
    @click.option('--val', disallow_empty=True)
    def cmd(val):
        pass
    assert cmd is not None

def test_new__R1__argument_accepts_disallow_empty_parameter():
    @click.command()
    @click.argument('val', disallow_empty=True)
    def cmd(val):
        pass
    assert cmd is not None

def test_new__R2__option_rejects_empty_string():
    result = run(['--name', ''])
    assert result.exit_code != 0

def test_new__R2__argument_rejects_empty_string():
    @click.command()
    @click.argument('val', disallow_empty=True)
    def cmd(val):
        click.echo(val)
    
    runner = CliRunner()
    result = runner.invoke(cmd, [''])
    assert result.exit_code != 0

def test_new__R3__option_rejects_whitespace_only_string():
    result = run(['--name', '   '])
    assert result.exit_code != 0

def test_new__R3__argument_rejects_whitespace_only_string():
    @click.command()
    @click.argument('val', disallow_empty=True)
    def cmd(val):
        click.echo(val)
    
    runner = CliRunner()
    result = runner.invoke(cmd, ['   '])
    assert result.exit_code != 0

def test_preserved__R1_R2_R3__standard_option_and_argument_behavior():
    @click.command()
    @click.option('--foo')
    @click.argument('bar')
    def standard_cmd(foo, bar):
        click.echo(f"foo:{foo} bar:{bar}")

    runner = CliRunner()
    result = runner.invoke(standard_cmd, ['baz', '--foo', ''])
    assert result.exit_code == 0
    assert "foo: bar:baz" in result.output


# ---- pivot tests: expectations derived from the ticket ----
def test_new__R3__pivot_probe():
    outcome = run(['--name', '   '], env={}, input=None)
    assert (outcome.exit_code != 0), 'R3: the command exits with a non‑zero status because validation failed'
    assert (outcome.exception_type is None), 'R3: no uncaught exception is propagated (Click handled the error)'
    assert ('--name' in outcome.output), 'R3: the error output mentions the option that was rejected'
