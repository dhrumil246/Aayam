import pytest

from factory.ui.inputs import MAX_LEN, check_invocation


@pytest.mark.parametrize("text, argv", [
    ("cli --json --yaml", ["--json", "--yaml"]),
    ("  cli  ", []),
    ("cli --name 'Ada Lovelace'", ["--name", "Ada Lovelace"]),
    ("cli --sep ';'", ["--sep", ";"]),
    ('cli --msg "a | b > c"', ["--msg", "a | b > c"]),
])
def test_valid_commands(text, argv):
    assert check_invocation(text) == (argv, "")


@pytest.mark.parametrize("text, words", [
    ("", "Type a command"),
    ("   ", "Type a command"),
    ("cli " + "x" * MAX_LEN, "under 300"),
    ("cli --json; rm -rf /", "“;” is a shell operator"),
    ("cli --json | cat", "“|” is a shell operator"),
    ("cli --json > out.txt", "“>” is a shell operator"),
    ("cli $(whoami)", "“$(” is a shell operator"),
    ("cli `whoami`", "“`” is a shell operator"),
    ("cli --name 'Ada", "Close every quote"),
    ("python cli --json", "Start with `cli`"),
    ("--json --yaml", "Start with `cli`"),
])
def test_rejected_commands(text, words):
    argv, error = check_invocation(text)
    assert argv is None
    assert words in error


def test_other_program_name():
    assert check_invocation("app --x", prog="app") == (["--x"], "")
