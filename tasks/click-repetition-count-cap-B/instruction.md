# Introduce a 'max_count' parameter on click

## Background

Introduce a 'max_count' parameter on click.Option that restricts the maximum number of times a repeating flag (e.g., count=True or multiple=True) can be specified on the command line, raising a UsageError if the user exceeds the specified limit.

Clipping excess verbosity flags or debug levels is useful for end-users who might pass repetitive aliases in shell scripts or configuration wrappers, letting the command proceed gracefully at maximum intensity.

## Requirements

1. **R1:** Option accepts a 'max_count' parameter to restrict the maximum number of times a repeating option can be specified.
2. **R2:** When the user exceeds 'max_count' for a repeating option, Click silently caps the accumulated value at the 'max_count' threshold rather than raising an error, treating any excess occurrences as redundant.

## Public API

```python
click.Option(..., max_count=None)
```

## Left to you

- Custom exit codes for max_count violations

## How it will be checked

- Existing `click` tests must continue to pass.
- New tests will invoke a `click` command using `CliRunner` and the public `click` API.
