You are checking whether a feature ticket for the Python library `click` decides the correct behaviour
for one specific command-line call. Use only the ticket; do not guess what the author "probably meant".

## Ticket

{ticket}

## The demo app

This small click program, written from the ticket, is what the call runs:

```python
{demo_app}
```

## The call

The demo app was invoked with argv {argv}, environment {env} and stdin {stdin}.
A result that is a crash (an unexpected Python exception) is never consistent with the ticket.

Two implementations produced these results:

Result 1:
```json
{outcome_1}
```

Result 2:
```json
{outcome_2}
```

Answer:
- `ticket_decides`: does the ticket's text determine what the correct result for this call is?
- `allowed_1` / `allowed_2`: is each result consistent with the ticket?
- `rationale`: one or two sentences quoting the ticket text you relied on.
- `missing_clause`: if the ticket does not decide it, one sentence that would; otherwise "".

Reply with JSON only:
{{"ticket_decides": true, "allowed_1": true, "allowed_2": false, "rationale": "...", "missing_clause": ""}}
