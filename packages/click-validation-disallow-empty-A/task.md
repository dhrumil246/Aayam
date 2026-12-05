# A new 'disallow_empty' parameter on `click.Option` and `click.Argument`

## Background

Strict configuration parsers want to prevent users from accidentally passing blank strings via flags like `--name=""` or `--name="   "` when a meaningful identifier is strictly required.

## Requirements

1. **R1:** Option and Argument accept a 'disallow_empty' boolean parameter that validates string-based inputs after type coercion.
2. **R2:** When an empty string is provided, Click raises a BadParameter validation error.
3. **R3:** Whitespace-only strings are treated as empty values and rejected alongside zero-length strings.

## Public API

```python
click.Option(..., disallow_empty: bool = False)
click.Argument(..., disallow_empty: bool = False)
```

## Left to you

- Exact wording of the BadParameter error message when a string is rejected.

## How it will be checked

- Existing `click` tests must continue to pass.
- New tests will invoke a `click` command using `CliRunner` and the public `click` API.
