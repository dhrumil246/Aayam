# A new `xor_group` parameter on `click

## Background

A new `xor_group` parameter on `click.Option` that accepts a string identifier to link options into an exclusive-or requirement pool, where exactly zero or one option from the pool may be provided, raising a usage error if more than one is supplied.

Silent rightmost-wins resolution is preferred in wrapper CLI tools or aliases where users frequently override default configuration flags by appending a more specific flag at the end of the command line.

## Requirements

1. **R1:** The Option class accepts a new xor_group string parameter to link options into an exclusive-or requirement pool.
2. **R2:** When multiple options belonging to the same xor_group are provided, Click resolves the conflict by keeping only the rightmost (last-specified) option on the command line and silently discarding the preceding ones without error.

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
