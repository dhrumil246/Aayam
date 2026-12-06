"""Plain-language explanations for the Try it page, built from each pair's own data. Owner: Urja.

Nothing here is written per pair: the options come from parsing the pair's demo
program, the rules from its contracts, the title from its ticket.
"""
from __future__ import annotations

import ast
import re
import shlex
from dataclasses import dataclass, field

# Keyword arguments plain click (8.x) already has; anything else on an option is the new feature.
STANDARD = {"help", "is_flag", "flag_value", "type", "default", "required", "count", "multiple", "nargs",
            "prompt", "confirmation_prompt", "hide_input", "envvar", "show_default", "show_envvar",
            "show_choices", "hidden", "metavar", "callback", "expose_value", "is_eager", "secondary",
            "allow_from_autoenv", "prompt_required", "shell_complete", "deprecated", "auto_envvar_prefix"}


@dataclass
class Option:
    flags: list[str]
    kind: str                 # "on/off switch", "counter", "takes a value"
    help: str = ""
    new: dict[str, str] = field(default_factory=dict)  # the new feature's settings, as source text

    def sample(self) -> list[str]:
        """One way to use this option on its own."""
        return [self.flags[0]] + (["example"] if self.kind == "takes a value" else [])


def program_options(demo_app: str) -> list[Option]:
    """The options of the demo program's `cli` command, in the order the user sees them."""
    try:
        tree = ast.parse(demo_app)
    except SyntaxError:
        return []
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef):
            continue
        for dec in node.decorator_list:
            if not (isinstance(dec, ast.Call) and getattr(dec.func, "attr", "") == "option"):
                continue
            flags = [a.value for a in dec.args if isinstance(a, ast.Constant) and str(a.value).startswith("-")]
            kw = {k.arg: k.value for k in dec.keywords if k.arg}
            const = lambda k: kw[k].value if k in kw and isinstance(kw[k], ast.Constant) else None  # noqa: E731
            kind = ("counter" if const("count") else
                    "on/off switch" if const("is_flag") or "flag_value" in kw else "takes a value")
            found.append(Option(flags=flags, kind=kind, help=const("help") or "",
                                new={k: ast.unparse(v) for k, v in kw.items() if k not in STANDARD}))
    return found


def ticket_title(ticket: str) -> str:
    """The ticket's first heading, without the leading #."""
    for line in ticket.splitlines():
        if line.startswith("#"):
            return line.lstrip("#").strip()
    return ""


def exit_meaning(code: int) -> str:
    return {0: "success", 1: "the program failed", 2: "click refused the command line (usage error)"}.get(
        code, "an error")


@dataclass
class Example:
    label: str
    command: str
    why: str


def examples(pair, prog: str = "cli") -> list[Example]:
    """Ready commands for the pair, each with what it tests and what a user should expect."""
    a, b = pair.contracts["A"], pair.contracts["B"]
    req = a.pivot()
    out = [Example(f"The disputed case: {prog} {shlex.join(a.probe.argv)}", f"{prog} {shlex.join(a.probe.argv)}",
                   f"This is exactly the situation the two tickets disagree about ({req.id}). If each solution "
                   "follows its own ticket, the two should behave differently here.")]
    if b.probe.argv != a.probe.argv:
        out.append(Example(f"The disputed case, B's version: {prog} {shlex.join(b.probe.argv)}",
                           f"{prog} {shlex.join(b.probe.argv)}",
                           "Ticket B's own test of the rule that differs. Expect the two to behave differently."))
    for opt in program_options(a.demo_app)[:2]:
        cmd = f"{prog} {shlex.join(opt.sample())}"
        out.append(Example(f"One option on its own: {cmd}", cmd,
                           "Uses one option by itself. Both tickets share the rules for this, so both solutions "
                           "should behave the same: a test using only this can't tell them apart."))
    out.append(Example(f"Help text: {prog} --help", f"{prog} --help",
                       "Lists the program's options. Expect the same on both."))
    return out


def plain_rule(text: str) -> str:
    """A requirement sentence with code-looking words set as code."""
    return re.sub(r"(?<![`\w])(--?[\w-]+|\w+_\w+)(?![`\w])", r"`\1`", text)
