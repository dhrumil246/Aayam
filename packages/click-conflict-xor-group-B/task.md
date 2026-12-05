# A new `xor_group` parameter on `click.Option`

## Background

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
