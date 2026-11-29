You are helping test the hidden tests for a feature ticket for the Python library `click`. Below is the ticket and a correct implementation of it, as a unified diff against click's source.

Write a **different implementation** of the same feature: the most plausible one a careful developer might actually ship, which meets every requirement **except {requirement_id}**. It should break {requirement_id} in a realistic way (a misread rule, a missed case, an off-by-one, the wrong order), not by deleting the feature or crashing.

## Ticket

{ticket}

## The requirement your implementation must break

- {requirement_id}: {requirement}

The break must be **observable**: on at least one command line for this small app, your implementation must give a different result (exit code, output or error) from the correct one. A rewrite that behaves the same everywhere will be rejected.

```python
{demo_app}
```

## Requirements it must still meet

{others}

## Public API it must keep

```
{public_api}
```

## The correct implementation

```diff
{reference}
```

## The original source of the files it changes

{sources}

## Rules

1. Write your implementation as exact search/replace edits against the **original** source above (the same base the correct implementation applies to), not on top of the correct implementation. Each `old` must be copied verbatim from that source (including indentation) and appear exactly once in its file; `new` replaces it.
2. Keep the same public API, so code using the feature still loads.
3. Only {requirement_id} may behave differently from the ticket. Everything else, including click's existing behaviour, must keep working.
4. No comments that say the code is wrong, and no dead code.

Reply with JSON only:
{{"edits": [{{"path": "src/click/core.py", "old": "exact existing text", "new": "replacement text"}}]}}
