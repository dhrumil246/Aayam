Score this proposed twin feature for `pallets/click` on a 1–5 rubric (5 = best).

Policy A and Policy B are deliberately alternative rules for the same feature: each becomes its own,
separate ticket, and only one of them is ever implemented in a given codebase. That they cannot both hold
is intended; judge the feature with either policy as a design on its own, and do not lower any score
because the two policies conflict.

1. `fit`: How naturally it fits `click`'s existing architecture and API style.
2. `reason`: How compelling and distinct the two stakeholder reasons (`reason_a`, `reason_b`) are.
3. `usefulness`: Whether real `click` users would genuinely want this feature.

Feature: {feature}
Policy A: {policy_a} (Reason: {reason_a})
Policy B: {policy_b} (Reason: {reason_b})

Click surface map:
{surface}

Reply with JSON only:
{{
  "fit": 1-5,
  "reason": 1-5,
  "usefulness": 1-5,
  "comment": "<one sentence>"
}}
