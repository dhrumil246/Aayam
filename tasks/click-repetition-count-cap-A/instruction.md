# Introduce a 'max_count' parameter on click

## Background

Introduce a 'max_count' parameter on click.Option that restricts the maximum number of times a repeating flag (e.g., count=True or multiple=True) can be specified on the command line, raising a UsageError if the user exceeds the specified limit.

Strict validation is essential for tools wrapping underlying APIs or system binaries that enforce hard argument cardinality limits, failing fast to prevent malformed upstream payloads.

## Requirements

1. **R1:** Option accepts a 'max_count' parameter to restrict the maximum number of times a repeating option can be specified.
2. **R2:** When the user exceeds 'max_count' for a repeating option, Click aborts immediately during argument parsing with a UsageError indicating that the option was provided too many times.

## Public API

```python
click.Option(..., max_count=None)
```

## Left to you

- Custom exit codes for max_count violations

## How it will be checked

- Existing `click` tests must continue to pass.
- New tests will invoke a `click` command using `CliRunner` and the public `click` API.
