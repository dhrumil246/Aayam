# A new `xor_group` parameter on `click

## Background

A new `xor_group` parameter on `click.Option` that accepts a string identifier to link options into an exclusive-or requirement pool, where exactly zero or one option from the pool may be provided, raising a usage error if more than one is supplied.

Strict validation is preferred in automation and CI/CD tools where passing ambiguous or redundant conflicting flags indicates a user typo or script bug that should fail fast rather than lead to unpredictable execution.

## Requirements

1. **R1:** The Option class accepts a new xor_group string parameter to link options into an exclusive-or requirement pool.
2. **R2:** When multiple options belonging to the same xor_group are provided, Click immediately aborts parsing and raises a usage error listing all conflicting option names found in the input.

## Public API

```python
click.Option(..., xor_group: Optional[str] = None)
```

## Left to you

- Exact formatting string of the usage error listing conflicting option names.
- Behavior when xor_group options are mixed with default values.

## How it will be checked

- Existing `click` tests must continue to pass.
- New tests will invoke a `click` command using `CliRunner` and the public `click` API.
