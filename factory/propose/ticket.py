"""Public Markdown ticket rendering from a frozen contract. Owner: Akshat."""
from __future__ import annotations

import re

from factory.schema import Contract, Seed


def _title_from_feature(feature: str) -> str:
    """The feature's subject: its first sentence up to the first clause break.

    `seed.feature` is written with policy A's behaviour, so only the leading noun phrase
    ("Add an `x` parameter to click.Option") is safe for both twins. Dots inside names
    like `click.Option` don't end the sentence.
    """
    first = re.split(r"\.\s", feature.strip().splitlines()[0] + " ", maxsplit=1)[0].strip().rstrip(".")
    first = re.split(r",| \(| that | which | where | so that | accepting ", first, maxsplit=1)[0].strip()
    return first if len(first) <= 80 else first[:80].rsplit(" ", 1)[0]


def render_ticket(contract: Contract, seed: Seed) -> str:
    """Render a standalone Markdown ticket for one side without leaking the twin."""
    # Background is the side's own reason only: seed.feature describes policy A's behaviour,
    # so putting it in B's ticket contradicted B's requirements.
    reason = seed.reason_a if contract.side == "A" else seed.reason_b
    title = _title_from_feature(seed.feature)

    req_lines = "\n".join(f"{i}. **{r.id}:** {r.text}" for i, r in enumerate(contract.requirements, 1))
    if contract.open_items:
        open_lines = "\n".join(f"- {item}" for item in contract.open_items)
    else:
        open_lines = "- Nothing is left open; follow the requirements above."

    text = (
        f"# {title}\n\n"
        f"## Background\n\n"
        f"{reason.strip()}\n\n"
        f"## Requirements\n\n"
        f"{req_lines}\n\n"
        f"## Public API\n\n"
        f"```python\n{contract.public_api.strip()}\n```\n\n"
        f"## Left to you\n\n"
        f"{open_lines}\n\n"
        f"## How it will be checked\n\n"
        f"- Existing `click` tests must continue to pass.\n"
        f"- New tests will invoke a `click` command using `CliRunner` and the public `click` API.\n"
    )
    if re.search(r"\bpolicy [AB]\b", text, re.I):
        raise ValueError("ticket text names 'policy A/B', which leaks the twin")
    return text
