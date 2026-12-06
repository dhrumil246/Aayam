"""Static evidence report (design §16), from saved run files only. Owner: Heet.

Plain HTML with inline CSS and no scripts, so it opens offline.
"""
from __future__ import annotations

import json
import time
from collections import Counter
from html import escape
from pathlib import Path
from string import Template

from factory.schema import Pair, load

FAMILIES = ["conflict", "precedence", "repetition", "validation", "lifecycle", "deprecation", "retry"]
VERDICTS = ["pass", "solver_mistake", "grader_mistake", "ambiguous_ticket", "solver_failed_to_build"]
BASIC = ["G1", "G2", "G3", "G4"]


def _json(path: Path, default):
    return json.loads(path.read_text()) if path.exists() else default


def _table(headers: list[str], rows: list[list], row_class: list[str] | None = None) -> str:
    head = "".join(f"<th>{escape(h)}</th>" for h in headers)
    body = "".join(f'<tr class="{(row_class or [""] * len(rows))[i]}">' + "".join(f"<td>{c}</td>" for c in r) + "</tr>"
                   for i, r in enumerate(rows))
    return f'<div class="scroll"><table><tr>{head}</tr>{body}</table></div>' if rows else '<p class="note">None yet.</p>'


def _mark(ok: bool | None) -> str:
    return "–" if ok is None else ('<span class="ok">pass</span>' if ok else '<span class="bad">fail</span>')


def _gate(pair: Pair, gate: str, side: str | None = None):
    return next((g for g in pair.gates if g.gate == gate and (side is None or g.detail.get("side") == side)), None)


def _section(title: str, html: str) -> str:
    return f"<h2>{escape(title)}</h2>{html}"


def build_report(runs_dir: Path, out: Path) -> Path:
    runs_dir, out = Path(runs_dir), Path(out)
    entries = []
    for p in sorted(runs_dir.glob("*/pair.json")):
        entries.append((load(Pair, p), _json(p.parent / "state.json", {})))
    accepted = [(p, s) for p, s in entries if p.status == "accepted"]
    costs = Counter()
    for line in (runs_dir / "costs.jsonl").read_text().splitlines() if (runs_dir / "costs.jsonl").exists() else []:
        if line.strip():
            row = json.loads(line)
            costs[row.get("pair_id")] += row.get("usd", 0)

    # 1. Headline: held-out wrong patches accepted by initial vs final graders.
    sides = [(f'{p.seed.pair_id} {g.detail.get("side")}', g.detail) for p, _ in entries for g in p.gates
             if g.gate == "G6h"]
    g6h = [d for _, d in sides]
    # A side whose initial grader also rejected the correct reference rejected everything: its initial
    # count isn't evidence, so the side is left out of both counts and named in a note instead.
    compared = [d for d in g6h if d.get("initial_passes_reference") is not False]
    broken = [(n, d) for n, d in sides if d.get("initial_passes_reference") is False]
    # None = the only valid alternative turned out wrong (G6h note): no evidence either way, so not counted
    alts = [d["valid_alt_passes"] for d in g6h if d.get("valid_alt_passes") is not None]
    headline = '<div class="headline">' + "".join(
        f'<div class="stat"><b>{v}</b><span>{escape(k)}</span></div>' for k, v in [
            ("held-out wrong patches accepted by the initial graders", sum(d.get("initial_accepted_wrong", 0) for d in compared)),
            ("accepted by the final graders", sum(d.get("final_accepted_wrong", 0) for d in compared)),
            ("valid alternatives accepted by the final graders", f"{sum(map(bool, alts))}/{len(alts)}" if alts else "none yet"),
            ("pairs accepted / attempted", f"{len(accepted)}/{len(entries)}"),
        ]) + "</div>"
    notes = [f"Left out of both counts: {escape(n)}. Its initial grader also rejected the correct solution, so its "
             f"rejections aren't evidence; its final grader accepts {d.get('final_accepted_wrong', 0)} held-out wrong "
             "patch(es)." for n, d in broken]
    for n, d in sides:
        worse = [r for r in d.get("per_patch", {}).values() if r.get("kind") == "heldout_wrong"
                 and "verdict" not in r and r.get("final") and r.get("initial") is False]
        if worse and d.get("initial_passes_reference") is None:
            notes.append(f"{escape(n)}: the final grader accepts {len(worse)} held-out wrong patch(es) the initial "
                         "grader rejected. This run predates the check of the initial grader against the correct "
                         "solution, so whether that rejection was evidence isn't recorded.")
    parts = [_section("Held-out result (headline)", headline + '<p class="note">Held-out patches were written from '
                      "the ticket only, before any reference existed, and never fed a grader repair.</p>"
                      + "".join(f'<p class="note">{t}</p>' for t in notes))]

    # 2. Pairs and their status; drafts greyed with their current stage.
    rows, classes = [], []
    for p, s in entries:
        stage = (s.get("done") or ["(not started)"])[-1]
        status = "accepted" if p.status == "accepted" else (f"draft, at {stage}" if p.status == "draft" else "rejected")
        rows.append([f"<code>{escape(p.seed.pair_id)}</code>", escape(p.seed.family), escape(status),
                     escape(p.reject_reason or "")])
        classes.append("draft" if p.status == "draft" else "")
    reasons = Counter((p.reject_reason or "").split(":")[0] for p, _ in entries if p.status == "rejected")
    parts.append(_section("Pairs", _table(["Pair", "Family", "Status", "Reject reason"], rows, classes)
                          + (f'<p class="note">Rejections by gate: {escape(", ".join(f"{k}: {v}" for k, v in sorted(reasons.items())))}</p>'
                             if reasons else "")))

    # 3. Basic validation matrix (G1-G4 per side). Cross-grade separation (G5) is a gate here, not a result.
    rows = [[f"<code>{escape(p.seed.pair_id)}</code>", side,
             *[_mark(g.passed if (g := _gate(p, gate, side)) else None) for gate in BASIC],
             _mark(g.passed if (g := _gate(p, "G5")) else None)]
            for p, _ in entries for side in ("A", "B")]
    parts.append(_section("Basic validation matrix", _table(["Pair", "Side", "G1 fail-before", "G2 pass-after",
                                                             "G3 stable", "G4 public API", "G5 separation"], rows)))

    # 4. Pivot probes and differential-search findings.
    rows = []
    for p, _ in entries:
        g5 = _gate(p, "G5")
        outs = g5.detail.get("outcomes", {}) if g5 else {}
        probe = p.contracts["A"].probe.argv if "A" in p.contracts else []
        rows.append([f"<code>{escape(p.seed.pair_id)}</code>", f"<code>{escape(' '.join(probe))}</code>",
                     *[f"<pre>exit {o.get('exit_code')}\n{escape(o.get('output', ''))}</pre>" if (o := outs.get(s)) else "–"
                       for s in ("A", "B")],
                     escape(str(len(p.findings[0].invocation.argv))) if p.findings else "–"])
    parts.append(_section("Pivot probes", _table(["Pair", "Probe argv", "Reference A outcome", "Reference B outcome",
                                                  "Smallest search case (tokens)"], rows)))

    # 5. Mutant kill rate per requirement.
    per_req: dict[str, list[int]] = {}
    for p, _ in entries:
        for side in ("A", "B"):
            if g6 := _gate(p, "G6", side):
                for path, req in g6.detail.get("mutant_requirements", {}).items():
                    k = per_req.setdefault(f"{p.seed.pair_id} {side} {req}", [0, 0, 0])
                    k[0] += path in g6.detail.get("killed", {})
                    k[1] += path in g6.detail.get("equivalent", {})
                    k[2] += 1
    # Why each mutant the grader didn't kill was excused (equivalent) or kept (gap / unclear).
    checks = [[f"<code>{escape(p.seed.pair_id)}</code>", side, escape(Path(path).name), escape(c.get("verdict", "")),
               escape(c.get("reason", "")),
               f"<code>{escape(' '.join((c.get('invocation') or {}).get('argv', [])))}</code>",
               escape("; ".join(c.get("mutant_failed", [])))]
              for p, _ in entries for side in ("A", "B") if (g6 := _gate(p, "G6", side))
              for path, c in g6.detail.get("survivor_checks", {}).items()]
    parts.append(_section("Mutant kill rate", _table(
        ["Pair / side / requirement", "Killed", "Equivalent (judged against the ticket)", "Total"],
        [[escape(k), *v] for k, v in sorted(per_req.items())])
        + "<h3>Mutants the grader didn't kill</h3>"
        + _table(["Pair", "Side", "Mutant", "Verdict", "Why", "Distinguishing input", "Ticket assertions it broke"],
                 checks)))

    # 6. Blind solver and three-way diagnosis.
    verdicts = Counter(r["diagnosis"]["verdict"] for _, s in entries for r in (s.get("solver") or {}).values())
    examples = [[f"<code>{escape(p.seed.pair_id)}</code>", escape(key), escape(r["diagnosis"]["verdict"]),
                 escape(r["diagnosis"].get("rationale", ""))]
                for p, s in entries for key, r in (s.get("solver") or {}).items()]
    built = sum(v for k, v in verdicts.items() if k != "solver_failed_to_build")
    parts.append(_section("Blind solver and diagnosis",
                          _table(["Verdict", "Count"], [[escape(v), verdicts.get(v, 0)] for v in VERDICTS])
                          + f'<p class="note">Pass rate {verdicts.get("pass", 0)}/{built} among patches that built; '
                            "patches that failed to build are kept out of the diagnosis counts.</p>"
                          + _table(["Pair", "Model:side", "Verdict", "Judge rationale"], examples)))

    # 7. Requirement sensitivity per model.
    rows = []
    for f in sorted(runs_dir.glob("sensitivity_*.json")):
        d = _json(f, {})
        labels = Counter(r["label"] for r in d.get("pairs", []))
        rates = d.get("rates", {})
        rows.append([escape(d.get("model", f.stem)), rates.get("shared_pass"), rates.get("pivot_pass"),
                     rates.get("same_outcome"), escape(", ".join(f"{k}: {v}" for k, v in sorted(labels.items()))),
                     escape(", ".join(d.get("excluded_shared_fail", [])) or "–")])
    parts.append(_section("Requirement sensitivity", _table(
        ["Model", "Shared pass", "Pivot pass", "Same outcome", "Labels", "Excluded (shared fail)"], rows)
        + '<p class="note">Observations only: "same outcome" means both patches produced the same outcome on '
          "the distinguishing case.</p>"))

    # 8. Family coverage and cost per accepted package (two packages per pair).
    cover = Counter((p.seed.family, p.status) for p, _ in entries)
    parts.append(_section("Family coverage", _table(["Family", "Accepted", "Rejected", "Draft"],
                                                    [[f, cover[f, "accepted"], cover[f, "rejected"], cover[f, "draft"]]
                                                     for f in FAMILIES])))
    parts.append(_section("Cost per package", _table(["Pair", "Total USD", "Per package"], [
        [f"<code>{escape(p.seed.pair_id)}</code>", f"{costs[p.seed.pair_id]:.2f}", f"{costs[p.seed.pair_id] / 2:.2f}"]
        for p, _ in entries])))

    html = Template((Path(__file__).parent / "template.html").read_text()).substitute(
        subtitle=escape(f"{len(entries)} pairs from {runs_dir}, built {time.strftime('%Y-%m-%d %H:%M')}"),
        body="\n".join(parts))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out
