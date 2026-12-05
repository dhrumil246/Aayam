# A new 'disallow_empty' parameter on `click.Option` and `click.Argument`

## Background

Some legacy text-processing pipelines explicitly distinguish between an unprovided option and an intentionally submitted blank string or whitespace padding, requiring whitespace to pass through validation.

## Requirements

1. **R1:** Option and Argument accept a 'disallow_empty' boolean parameter that validates string-based inputs after type coercion.
2. **R2:** When an empty string is provided, Click raises a BadParameter validation error.
3. **R3:** Whitespace-only strings are treated as valid non-empty inputs and only strictly zero-length strings are rejected.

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
