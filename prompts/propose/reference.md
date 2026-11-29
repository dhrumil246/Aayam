Change `pallets/click` to implement ONLY the ticket below.

Rules:
- Modify library code under `src/` only. NEVER modify `tests/`.
- Follow all requirements and the Public API exactly.
- Reply with JSON only: exact search/replace edits against the source files shown below. Each `old` must be
  copied verbatim from those files (including indentation), include enough surrounding context (at least 5-8 lines,
  such as the enclosing `def` or unique neighbouring lines) so it appears **exactly once** in its file, and `new`
  replaces it with your implementation. Never return an empty `edits` list. The diff is built from your edits, so don't write one.
  {{"edits": [{{"path": "src/click/core.py", "old": "exact existing text", "new": "replacement text"}}]}}

Ticket:
{ticket}

Public API:
{public_api}

Source files:
{files_content}

{feedback}
