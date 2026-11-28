Below is a feature request for the Python library `click`.

{ticket}

List {n} different, realistic mistakes a careful developer could still ship when implementing it. Each
mistake must break exactly one numbered requirement, look correct at a glance, and leave the other
requirements working. Prefer subtle mistakes (argument order, edge cases, partial messages, matching
rules) over crashes or obviously missing features.

Reply with JSON only:
{{"mistakes": [{{"requirement_id": "R2", "mistake": "one sentence describing the wrong behaviour"}}]}}
