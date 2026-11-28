Implement this feature request for `click`, fully and correctly. Every requirement must hold and click's
existing tests must keep passing.

{ticket}

Use a different design from the most obvious one: put the logic in another class or layer than a first
attempt would (for example where the `Command` or `Context` processes parsed parameters instead of
inside the parameter class), so the result is a genuinely independent implementation.
