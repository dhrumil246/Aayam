"""Ticket-derived expectations for a probe.

Owner: Urja. Expected outcomes come from one ticket only, never from a
reference's output. Imported by Heet's code, so keep it free of any
reference-patch knowledge.
"""
from __future__ import annotations

import ast
import json

from factory.llm import llm_json, load_prompt
from factory.schema import Assertion, Invocation, Outcome

OUTCOME_FIELDS = {"exit_code", "output", "exception_type"}
STR_METHODS = {"lower", "count", "find", "strip", "splitlines"}
COMPARE_OPS = (ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.In, ast.NotIn)
MAX_TRIES = 3  # first try + 2 retries


APP_SECTION = """
## The app being run

This is the `cli` command the run invokes. It was written from the ticket (not from any implementation), so use it to see which options, environment variables and settings are in play, e.g. whether the rule {requirement_id} describes is switched on for this run.

```python
{demo_app}
```
"""
EMPTY_ALLOWED = ("If the ticket determines nothing about this run for requirement {requirement_id}, "
                 "reply with an empty list `[]`.")
EMPTY_REFUSED = ("This run was chosen to exercise requirement {requirement_id}, so the ticket determines "
                 "something about its result. Read the ticket and the app closely (including how the app "
                 "configures the options) and assert it. An empty list is not accepted here.")


def derive_expectations(ticket: str, probe: Invocation, requirement_id: str, *, demo_app: str = "",
                        allow_empty: bool = False) -> list[Assertion]:
    """Ask a model, shown only `ticket`, the run and (if given) the demo app, what the ticket determines.

    `demo_app` is the contract's app, written from the ticket, so it stays within
    the ticket-only rule; without it, a rule that depends on how the app
    configures an option can't be decided. An empty reply is an error (and is
    retried) unless `allow_empty`: callers asking "does the ticket say anything
    about this input?" (equivalence, repair findings) pass True.
    """
    prompt = load_prompt(
        "validate", "expect",
        ticket=ticket,
        requirement_id=requirement_id,
        argv=json.dumps(probe.argv),
        env=json.dumps(probe.env, sort_keys=True),
        stdin=json.dumps(probe.input),
        app=APP_SECTION.format(requirement_id=requirement_id, demo_app=demo_app.strip()) if demo_app.strip() else "",
        empty_rule=(EMPTY_ALLOWED if allow_empty else EMPTY_REFUSED).format(requirement_id=requirement_id),
    )
    errors: list[str] = []
    for attempt in range(1, MAX_TRIES + 1):
        ask = prompt if not errors else (
            f"{prompt}\n\nAttempt {attempt} of {MAX_TRIES}. Your previous answer was rejected:\n"
            + "\n".join(f"- {e}" for e in errors)
            + "\nFix these and reply with the full JSON list again."
        )
        try:
            reply = llm_json(ask, role="expect")
        except json.JSONDecodeError as e:  # still broken after llm_json's own retry: one failed try, not a crash
            errors = [f"the reply was not valid JSON ({e}); it may have been cut off, so keep it short"]
            continue
        assertions, errors = _parse_reply(reply, requirement_id)
        if not assertions and not errors and not allow_empty:
            errors = [f"the ticket must determine something about this run for {requirement_id}; "
                      "an empty list is not accepted"]
        if not errors:
            return assertions
    raise ValueError(f"no valid expectations for {requirement_id} after {MAX_TRIES} tries: {errors}")


def _parse_reply(reply, requirement_id: str) -> tuple[list[Assertion], list[str]]:
    if isinstance(reply, dict) and isinstance(reply.get("assertions"), list):
        reply = reply["assertions"]
    if not isinstance(reply, list):
        return [], ["reply must be a JSON list of {\"description\", \"python\"} objects"]
    assertions, errors = [], []
    for i, item in enumerate(reply):
        if not (isinstance(item, dict) and isinstance(item.get("python"), str)):
            errors.append(f"item {i} needs a string \"python\" field")
            continue
        a = Assertion(requirement_id, str(item.get("description", "")), item["python"].strip())
        errors += [f"{a.python!r}: {e}" for e in validate_assertion(a)]
        assertions.append(a)
    return assertions, errors


def validate_assertion(a: Assertion) -> list[str]:
    """Return problems with `a.python` (empty list = safe to evaluate)."""
    try:
        tree = ast.parse(a.python, mode="eval")
    except SyntaxError as e:
        return [f"not a single Python expression: {e.msg}"]
    errors: list[str] = []
    body = tree.body
    if not isinstance(body, (ast.Compare, ast.BoolOp, ast.UnaryOp)):
        errors.append("must be a boolean check (a comparison, and/or, or not)")
    _check_node(body, errors)
    if not any(isinstance(n, ast.Name) and n.id == "outcome" for n in ast.walk(tree)):
        errors.append("never looks at `outcome`, so it can't tell outcomes apart")
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            sides = [node.left, *node.comparators]
            if any(ast.dump(x) == ast.dump(y) for x, y in zip(sides, sides[1:])):
                errors.append("compares an expression with itself")
    return errors


def _check_node(node: ast.AST, errors: list[str]) -> None:
    match node:
        case ast.BoolOp(op=ast.And() | ast.Or(), values=values):
            for v in values:
                _check_node(v, errors)
        case ast.UnaryOp(op=ast.Not(), operand=operand):
            _check_node(operand, errors)
        case ast.Compare(left=left, ops=ops, comparators=comparators):
            sides = [left, *comparators]
            for op, x, y in zip(ops, sides, sides[1:]):
                if isinstance(op, (ast.Is, ast.IsNot)):
                    if not any(isinstance(s, ast.Constant) and s.value is None for s in (x, y)):
                        errors.append("`is` / `is not` only against None")
                elif not isinstance(op, COMPARE_OPS):
                    errors.append(f"operator {type(op).__name__} not allowed")
            for s in sides:
                _check_node(s, errors)
        case ast.Constant(value=value):
            if not isinstance(value, (str, int, float, bool, type(None))):
                errors.append(f"literal {value!r} not allowed")
        case ast.Tuple(elts=elts) | ast.List(elts=elts):
            for e in elts:
                _check_node(e, errors)
        case ast.Attribute(value=ast.Name(id="outcome"), attr=attr):
            if attr not in OUTCOME_FIELDS:
                errors.append(f"outcome.{attr} not allowed (use {sorted(OUTCOME_FIELDS)})")
        case ast.Name(id="outcome"):
            pass
        case ast.Call(func=func, args=args, keywords=keywords):
            if keywords:
                errors.append("keyword arguments not allowed")
            match func:
                case ast.Name(id="len"):
                    if len(args) != 1:
                        errors.append("len() takes one argument")
                case ast.Attribute(value=target, attr=attr) if attr in STR_METHODS:
                    _check_node(target, errors)
                case ast.Name(id=name) | ast.Attribute(attr=name):
                    errors.append(f"call to {name} not allowed (only len() and {sorted(STR_METHODS)})")
                case _:
                    errors.append("call not allowed")
            for arg in args:
                _check_node(arg, errors)
        case ast.Name(id=name):
            errors.append(f"name {name} not allowed (only `outcome`)")
        case _:
            errors.append(f"{type(node).__name__} not allowed")


def check(assertions: list[Assertion], outcome: Outcome) -> list[tuple[Assertion, bool]]:
    """Evaluate each validated assertion against `outcome`.

    Raises ValueError if any assertion fails validation. An assertion that
    raises while evaluating (e.g. `.lower()` on a None exception_type) counts
    as not satisfied.
    """
    for a in assertions:
        if errors := validate_assertion(a):
            raise ValueError(f"invalid assertion {a.python!r}: {errors}")
    results = []
    for a in assertions:
        code = compile(a.python, "<assertion>", "eval")
        try:
            ok = bool(eval(code, {"__builtins__": {"len": len}}, {"outcome": outcome}))
        except Exception:
            ok = False
        results.append((a, ok))
    return results
