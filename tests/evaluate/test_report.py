import dataclasses
import json
import re

from factory.report.build import build_report
from factory.schema import GateResult, save


def test_report_offline(pair, tmp_path):
    runs = tmp_path / "runs"
    pair.gates = [GateResult(g, True, {"side": s}) for g in ("G1", "G2", "G3", "G4") for s in "AB"] + [
        GateResult("G5", True, {"side": None, "outcomes": {
            "A": {"exit_code": 2, "output": "Error: '--json' cannot be used together with '--yaml'."},
            "B": {"exit_code": 0, "output": "fmt=yaml verbose=False"}}}),
        GateResult("G6h", True, {"side": "A", "initial_accepted_wrong": 2, "final_accepted_wrong": 0,
                                 "valid_alt_passes": True}),
        GateResult("G6", True, {"side": "A", "killed": {}, "equivalent": {"m/mutant_A_R1.patch": "meets it"},
                                "mutant_requirements": {"m/mutant_A_R1.patch": "R1"},
                                "survivor_checks": {"m/mutant_A_R1.patch": {
                                    "verdict": "equivalent", "invocation": {"argv": ["--bar", "--foo"]},
                                    "reason": "the mutant meets everything the ticket requires", "mutant_failed": []}}}),
    ]
    save(pair, runs / pair.seed.pair_id / "pair.json")
    (runs / pair.seed.pair_id / "state.json").write_text(json.dumps({"done": ["finished"], "solver": {
        "m1:A": {"patch": {}, "diagnosis": {"verdict": "pass", "rationale": "ok"}}}}))
    draft = dataclasses.replace(pair, seed=dataclasses.replace(pair.seed, pair_id="retry-backoff", family="retry"),
                                status="draft", gates=[])
    save(draft, runs / "retry-backoff" / "pair.json")
    (runs / "retry-backoff" / "state.json").write_text(json.dumps({"done": ["seed", "G8"]}))
    (runs / "costs.jsonl").write_text(json.dumps({"pair_id": pair.seed.pair_id, "usd": 1.5}) + "\n")

    html = build_report(runs, tmp_path / "report" / "index.html").read_text(encoding="utf-8")

    headline = html.index("Held-out result")
    assert headline < html.index("Basic validation matrix") < html.index("Pivot probes")
    assert re.search(r"<b>2</b><span>held-out wrong patches accepted by the initial graders", html)
    assert re.search(r"<b>0</b><span>accepted by the final graders", html)
    assert "G1 fail-before" in html and html.count('<span class="ok">pass</span>') >= 8
    assert "fmt=yaml verbose=False" in html and "cannot be used together with" in html  # probe outcomes
    assert '<tr class="draft">' in html and "draft, at G8" in html  # drafts greyed with their stage
    assert "<td>retry</td><td>0</td><td>0</td><td>1</td>" in html  # family coverage
    assert "<td>1.50</td><td>0.75</td>" in html  # cost per package
    assert "mutant_A_R1.patch" in html and "the mutant meets everything the ticket requires" in html
    assert "<code>--bar --foo</code>" in html  # why a survivor was excused, with its distinguishing input
    assert "<script" not in html


def _g6h_report(pair, tmp_path, details):
    runs = tmp_path / "runs"
    pair.gates = [GateResult("G6h", True, d) for d in details]
    save(pair, runs / pair.seed.pair_id / "pair.json")
    return build_report(runs, tmp_path / "report" / "index.html").read_text(encoding="utf-8")


def test_headline_leaves_out_an_initial_grader_that_rejects_the_reference(pair, tmp_path):
    html = _g6h_report(pair, tmp_path, [
        {"side": "A", "initial_accepted_wrong": 2, "final_accepted_wrong": 0, "initial_passes_reference": True},
        {"side": "B", "initial_accepted_wrong": 0, "final_accepted_wrong": 1, "initial_passes_reference": False},
    ])
    assert re.search(r"<b>2</b><span>held-out wrong patches accepted by the initial graders", html)
    assert re.search(r"<b>0</b><span>accepted by the final graders", html)
    assert f"Left out of both counts: {pair.seed.pair_id} B" in html and "accepts 1 held-out wrong" in html


def test_headline_flags_a_regression_from_an_older_run(pair, tmp_path):
    per_patch = {"w1": {"kind": "heldout_wrong", "initial": False, "final": True},
                 "w2": {"kind": "heldout_wrong", "initial": False, "final": False}}
    html = _g6h_report(pair, tmp_path, [
        {"side": "B", "initial_accepted_wrong": 0, "final_accepted_wrong": 1, "per_patch": per_patch}])
    assert re.search(r"<b>1</b><span>accepted by the final graders", html)
    assert f"{pair.seed.pair_id} B: the final grader accepts 1 held-out wrong patch(es) the initial" in html
