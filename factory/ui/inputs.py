"""Checks a typed command before it reaches Docker, with one plain-English error. Owner: Urja."""
from __future__ import annotations

import re
import shlex

MAX_LEN = 300
_SHELL = re.compile(r"[;|&<>`]|\$\(")


def check_invocation(text: str, prog: str = "cli") -> tuple[list[str] | None, str]:
    """Return (argv without the program name, "") or (None, why it can't run)."""
    text = text.strip()
    if not text:
        return None, f"Type a command, for example `{prog} --help`."
    if len(text) > MAX_LEN:
        return None, f"That's {len(text)} characters; keep it under {MAX_LEN}."
    if m := _SHELL.search(_unquoted(text)):
        return None, (f"“{m.group()}” is a shell operator. Only one `{prog}` command runs here, "
                      "with no pipes, redirects or chaining; put it in quotes if you meant it as text.")
    try:
        words = shlex.split(text)
    except ValueError as e:
        return None, f"Can't read that: {e}. Close every quote you open."
    if words[0] != prog:
        return None, f"Start with `{prog}`, the demo program, e.g. `{prog} {shlex.join(words)}`."
    return words[1:], ""


def _unquoted(text: str) -> str:
    """The text with quoted parts blanked, so `--sep ';'` is allowed."""
    out, quote = [], None
    for ch in text:
        if quote:
            if ch == quote:
                quote = None
            out.append(" ")
        elif ch in "'\"":
            quote = ch
            out.append(" ")
        else:
            out.append(ch)
    return "".join(out)
