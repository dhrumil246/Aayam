# Add an 'exclusive' keyword to click

## Background

Add an 'exclusive' keyword to click.Option that accepts a list of other option names. When any option in the exclusive set receives a value from the command line, all other options in the set are marked as conflicting. During post-processing, Click detects when multiple mutually exclusive options are provided simultaneously and raises a UsageError.

Complex wrapper tools and automated script generators often append default flags dynamically, making non-fatal fallback behavior with a warning desirable so existing command pipelines continue to run without crashing.

## Requirements

1. **R1:** The click.Option class accepts an 'exclusive' parameter taking a list of other option names to establish mutual exclusion within the command.
2. **R2:** When any option in an exclusive set receives a value from the command line, all other options in the set are marked as conflicting.
3. **R3:** During post-processing, Click detects when multiple mutually exclusive options are provided simultaneously.
4. **R4:** Policy B silently drops all subsequently parsed conflicting options in favor of the first option encountered on the command line, logging a diagnostic warning to stderr instead of failing.

## Public API

```python
click.Option(..., exclusive=None)
```

## Left to you

- Whether exclusion applies across different subcommands in a group or strictly within a single command's parameter list.
- How exclusive option interactions are formatted in generated help text.

## How it will be checked

- Existing `click` tests must continue to pass.
- New tests will invoke a `click` command using `CliRunner` and the public `click` API.
