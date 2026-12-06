import pytest

from factory.ui import explain, shared
from factory.ui.inputs import check_invocation


def test_golden_program_options():
    opts = explain.program_options(shared.golden_pair().contracts["A"].demo_app)
    assert [o.flags for o in opts] == [["--json"], ["--yaml"], ["--verbose"]]
    assert [o.kind for o in opts] == ["on/off switch"] * 3
    assert opts[0].new == {"conflicts_with": "['--yaml']"} and opts[2].new == {}
    assert opts[0].help == "Output JSON."


@pytest.mark.parametrize("src, kind, new", [
    ("@click.option('-v', '--verbose', count=True, max_count=2)\ndef cli(verbose): pass", "counter",
     {"max_count": "2"}),
    ("@click.option('--name', type=click.STRING, disallow_empty=True)\ndef cli(name): pass", "takes a value",
     {"disallow_empty": "True"}),
])
def test_option_kinds_and_new_settings(src, kind, new):
    (opt,) = explain.program_options("import click\n@click.command()\n" + src)
    assert (opt.kind, opt.new) == (kind, new)


def test_unparsable_program_gives_no_options():
    assert explain.program_options("def (") == []


def test_every_pair_gets_runnable_examples():
    for name, pair in shared.load_pairs().items():
        exs = explain.examples(pair)
        assert check_invocation(exs[0].command)[0] == pair.contracts["A"].probe.argv, name  # the disputed case
        assert exs[-1].command == "cli --help"
        for e in exs:
            argv, error = check_invocation(e.command)
            assert argv is not None and not error, (name, e.command, error)
            assert e.why


def test_small_helpers():
    assert explain.ticket_title("intro\n# Add a conflicts_with parameter\n## Background") == \
        "Add a conflicts_with parameter"
    assert explain.exit_meaning(2).startswith("click refused")
    assert explain.plain_rule("Pass --foo with xor_group set; non-zero exit") == \
        "Pass `--foo` with `xor_group` set; non-zero exit"
