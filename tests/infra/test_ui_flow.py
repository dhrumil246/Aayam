"""factory/ui/flow.py: the stage timeline and the plain sentences the Factory page shows."""
from factory.schema import GateResult, Pair, RepoPin, Seed
from factory.ui import flow


def _run(status="accepted", reason=None, gates=(), done=()):
    seed = Seed("conflict-x", "conflict", "Add x.", "raise", "drop", "", "")
    pair = Pair(seed=seed, pin=RepoPin("pallets/click", "8.5.1", "0" * 40), gates=list(gates),
                status=status, reject_reason=reason)
    return flow.Run("conflict-x", pair, {"done": list(done)})


def _statuses(run):
    return {k: s for k, _, s in flow.timeline(run)}


def test_rejected_at_a_gate_marks_earlier_stages_done_and_later_ones_skipped():
    run = _run("rejected", "G9: 4", [GateResult("G9", False, {"mean": 3.0, "comment": "too niche"})],
               done=["surface", "seed", "G8"])
    s = _statuses(run)
    assert (s["G8"], s["G9"], s["contracts"], s["G6h"]) == ("done", "failed", "skipped", "skipped")
    assert flow.reject_sentence(run).startswith("A reviewer model rated its fit with click 3.0 out of 5, below")


def test_old_runs_without_a_stage_still_show_everything_before_the_failure_as_done():
    run = _run("rejected", "references: write_reference failed after 3 attempts: Probe raised unexpected "
                           "exception TypeError: Traceback ...", done=["surface", "seed", "G8", "G9", "contracts", "tickets"])
    s = _statuses(run)
    assert s["expectations"] == s["heldout"] == "done" and s["references"] == "failed"
    assert "crashed on the disputed case" in flow.reject_sentence(run)


def test_validation_failures_point_at_the_validate_stage_and_use_the_gate_sentence():
    g6 = GateResult("G6", False, {"killed": {"m1": ["t"]}, "survivors": ["m2"], "equivalent": {}, "side": "A"})
    run = _run("rejected", 'G6: {"killed": ...}', [g6])
    assert _statuses(run)["validate"] == "failed"
    assert flow.reject_sentence(run) == "Caught 1 of 2 deliberately broken versions; 1 slipped past the tests."


def test_unfinished_run_stops_at_the_first_stage_not_done():
    s = _statuses(_run("draft", done=["surface", "seed", "G8", "G9", "contracts"]))
    assert (s["contracts"], s["tickets"], s["references"]) == ("done", "stopped", "skipped")


def test_heldout_sentence_counts_only_graded_wrong_fixes():
    d = {"final_accepted_wrong": 1, "valid_alt_passes": None, "per_patch": {
        "w1": {"kind": "heldout_wrong", "final": True}, "w2": {"kind": "heldout_wrong", "final": False},
        "w3": {"kind": "heldout_wrong", "verdict": "did_not_apply"}, "alt": {"kind": "valid_alt"}}}
    assert flow.heldout_sentence(d) == ("Rejected 1 of 2 wrong fixes that were written before the tests existed; "
                                        "no usable alternative design to check against.")


def test_latest_gate_wins_after_a_repair():
    first, again = GateResult("G2", False, {"side": "A"}), GateResult("G2", True, {"side": "A"})
    assert flow.latest_gates(_run(gates=[first, again]).pair)[("G2", "A")] is again


def test_harbor_rows_and_differing_lines(tmp_path):
    md = tmp_path / "h.md"
    md.write_text("| Task | f | p | nop | oracle |\n|---|---|---|---|---|\n"
                  "| click-conflict-x-A | 3 | 2405 | 0.0 | 1.0 |\n| click-conflict-xy-A | 9 | 9 | 9 | 9 |\n")
    assert flow.harbor_rows("conflict-x", md) == {"A": {"fail_to_pass": "3", "pass_to_pass": "2405",
                                                        "nop": "0.0", "oracle": "1.0"}}
    assert flow.differing_lines("# T\nsame\nonly a\n", "# T\nsame\nonly b\n") == ({"only a"}, {"only b"})
