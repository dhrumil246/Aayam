Generate frozen twin contracts A and B for this `pallets/click` feature seed.

Seed:
- pair_id: {pair_id}
- family: {family}
- feature: {feature}
- policy_a: {policy_a}
- policy_b: {policy_b}

Click surface map:
{surface}

Rules:
1. Both contracts must have identical `demo_app`, `grammar`, `probe`, `public_api`, and non-pivot `requirements`.
2. Each contract must have **exactly one** requirement with `"pivot": true`, and both pivots must have the same `id` (e.g. `"R4"`).
3. `demo_app` must be valid Python that imports `click`, defines a top-level `cli` command or group using the new feature, and prints plain text (no ANSI colour or terminal width assumptions).
4. Every token in `probe.argv` must be drawable from `grammar`, `grammar.options` MUST be a non-empty list, any subcommand or positional token in `probe.argv` must appear in `grammar.args` `"values"`, and `probe` must trigger the pivot difference between A and B: under policy A and policy B the probe must give different outcomes (for example one exits with a usage error, the other succeeds). If the pivot depends on where a value comes from (an environment variable, a default map, a config file), the probe must use that source, e.g. through `probe.env`; plain command-line flags won't separate the twins.
5. `open_items` lists behaviours deliberately left unspecified.

{feedback}

Reply with JSON only. Each contract has exactly these fields, with these names:
{{
  "A": {{
    "pair_id": "{pair_id}",
    "side": "A",
    "family": "{family}",
    "requirements": [{{"id": "R1", "text": "one testable sentence", "pivot": false}}],
    "open_items": ["behaviour deliberately left unspecified"],
    "public_api": "the signature(s) the feature adds, as text",
    "demo_app": "Python source defining `cli`",
    "grammar": {{"options": [{{"flag": "--x", "kind": "flag"}}, {{"flag": "--name", "kind": "value", "values": ["a", ""]}}]}},
    "probe": {{"argv": ["--x"], "env": {{}}, "input": null}}
  }},
  "B": {{ the same fields, with "side": "B" }}
}}
