"""G6 mutants and G7 traceability, with a fake model and a fake sandbox (no Docker)."""
import pytest

from factory import sandbox
from factory.schema import Assertion, Finding, GateResult, Invocation, Outcome, Patch, TestRun
from factory.validate import expect, mutants, trace

DIFF = """--- a/src/click/core.py
+++ b/src/click/core.py
@@ -1,3 +1,3 @@
-old
+new
"""


def fenced_diff(req: str) -> str:
    return f"Here it is.\n\n```diff\n{DIFF.replace('new', 'new ' + req)}```\n"


# ---- make_mutants ------------------------------------------------------------

@pytest.fixture(autouse=True)
def fake_sources(monkeypatch):
    """The original source of the files the reference touches, without a real click checkout."""
    monkeypatch.setattr(mutants, "_sources", lambda ref: {"src/click/core.py": "old\n"})


def test_mutant_from_edits_json(fake_llm, tmp_path, contract_a):
    contract_a.requirements = contract_a.requirements[:1]
    ref = tmp_path / "ref.patch"
    ref.write_text(DIFF)
    bad = '{"edits": [{"path": "src/click/core.py", "old": "missing", "new": "x"}]}'
    good = '{"edits": [{"path": "src/click/core.py", "old": "old\\n", "new": "mutated\\n"}]}'
    fake_llm["replies"] = [bad, good]
    [p] = mutants.make_mutants(contract_a, "t", Patch(str(ref), "reference", side="A"), tmp_path / "m")
    assert "exactly once" in fake_llm["prompts"][1]
    assert "### src/click/core.py" in fake_llm["prompts"][0]  # the model sees the source it edits
    text = open(p.path).read()
    assert text.startswith("--- a/src/click/core.py") and "-old" in text and "+mutated" in text


def test_one_mutant_per_requirement(fake_llm, tmp_path, contract_a):
    ref = tmp_path / "ref_A.patch"
    ref.write_text(DIFF)
    fake_llm["replies"] = [fenced_diff(r.id) for r in contract_a.requirements]
    got = mutants.make_mutants(contract_a, "the ticket", Patch(str(ref), "reference", side="A"), tmp_path / "m")
    assert [p.requirement_id for p in got] == ["R1", "R2", "R3", "R4"]
    assert all(p.kind == "mutant" and p.side == "A" and p.model for p in got)
    for p in got:
        text = open(p.path).read()
        assert text.startswith("--- a/") and f"new {p.requirement_id}" in text
    # Each prompt targets exactly one requirement and includes the reference.
    for prompt, r in zip(fake_llm["prompts"], contract_a.requirements):
        assert r.text in prompt and DIFF in prompt and "the ticket" in prompt


def test_mutant_retries_non_diff(fake_llm, tmp_path, contract_a):
    contract_a.requirements = contract_a.requirements[:1]
    ref = tmp_path / "ref.patch"
    ref.write_text(DIFF)
    fake_llm["replies"] = ["I can't write that", fenced_diff("R1")]
    [p] = mutants.make_mutants(contract_a, "t", Patch(str(ref), "reference", side="A"), tmp_path / "m")
    assert p.requirement_id == "R1"
    assert len(fake_llm["prompts"]) == 2


def test_mutant_skipped_after_retries(fake_llm, tmp_path, contract_a):
    contract_a.requirements = contract_a.requirements[:1]
    ref = tmp_path / "ref.patch"
    ref.write_text(DIFF)
    fake_llm["replies"] = ["no", "no", "no"]
    assert mutants.make_mutants(contract_a, "t", Patch(str(ref), "reference", side="A"), tmp_path / "m") == []


# ---- g6_mutants --------------------------------------------------------------

def mutant(req, path=None):
    return Patch(path or f"m_{req}.patch", "mutant", side="A", requirement_id=req)


@pytest.fixture
def fake_runs(monkeypatch):
    """Map mutant path -> TestRun returned by the grader run."""
    results = {}

    def run_tests(pin, patches, test_files=None, repeat=1, pair_id=None, timeout=900):
        [m] = patches
        return results[m]

    monkeypatch.setattr(sandbox, "run_tests", run_tests)
    # By default search tells every survivor apart from the reference, and the
    # survivor breaks the ticket-derived assertion there (a real survivor).
    monkeypatch.setattr(mutants.search, "diff_search", lambda *a, **k: [GAP_FINDING])
    monkeypatch.setattr(expect, "derive_expectations", lambda ticket, inv, req: list(EXIT_2))
    return results


EXIT_2 = [Assertion("R4", "usage error", "outcome.exit_code == 2"),
          Assertion("R4", "names both", "'--json' in outcome.output and '--yaml' in outcome.output")]
REF_OUT = Outcome(2, "Error: Options '--json', '--yaml' cannot be used together.\n")
GAP_FINDING = Finding(Invocation(["--yaml", "--json"]), REF_OUT, Outcome(0, "fmt=json verbose=False\n"))
COSMETIC_FINDING = Finding(Invocation(["--yaml", "--json"]), REF_OUT,
                           Outcome(2, "Error: Options '--yaml', '--json' cannot be used together.\n"))


T = "_feature_tests/test_A.py::"


def test_g6_all_killed(fake_runs, pair):
    fake_runs.update({
        "m_R1.patch": TestRun([], {T + "test_new__R1__x": "missing_api"}, "l"),
        "m_R4.patch": TestRun([T + "test_new__R1__x"], {T + "test_new__R4__pivot_probe": "assertion"}, "l"),
    })
    g = mutants.g6_mutants(pair, "A", [mutant("R1"), mutant("R4")])
    assert g.gate == "G6" and g.passed
    assert g.detail["killed"] == {"m_R1.patch": [T + "test_new__R1__x"],
                                  "m_R4.patch": [T + "test_new__R4__pivot_probe"]}
    assert g.detail["survivors"] == []
    assert g.detail["mutant_requirements"] == {"m_R1.patch": "R1", "m_R4.patch": "R4"}


def test_g6_survivor_reported(fake_runs, pair):
    fake_runs.update({
        "m_R1.patch": TestRun([], {T + "test_new__R1__x": "assertion"}, "l"),
        "m_R3.patch": TestRun([T + "test_new__R1__x", T + "test_new__R3__y"], {}, "l"),
    })
    g = mutants.g6_mutants(pair, "A", [mutant("R1"), mutant("R3")])
    assert not g.passed
    assert g.detail["survivors"] == ["m_R3.patch"]


def test_g6_errors_are_not_kills(fake_runs, pair):
    """A mutant that doesn't apply or crashes everything is invalid, not killed."""
    fake_runs["m_R2.patch"] = TestRun([], {"_feature_tests/test_A.py": "error"}, "l")
    g = mutants.g6_mutants(pair, "A", [mutant("R2")])
    assert g.detail["killed"] == {} and g.detail["survivors"] == []
    assert g.detail["invalid"] == ["m_R2.patch"]
    assert not g.passed  # nothing was actually killed


def test_g6_no_mutants_fails(fake_runs, pair):
    assert not mutants.g6_mutants(pair, "A", []).passed


# ---- g7_trace ----------------------------------------------------------------

def g6_result(kills: dict[str, str]) -> GateResult:
    return GateResult("G6", True, {"killed": {p: ["t"] for p in kills}, "survivors": [],
                                   "mutant_requirements": kills})


def test_g7_passes(pair):
    g = trace.g7_trace(pair, "A", g6_result({"m1": "R1", "m2": "R2", "m3": "R3", "m4": "R4"}))
    assert g.gate == "G7" and g.passed, g.detail
    assert g.detail["requirements"]["R4"]["killed_mutants"] == ["m4"]
    assert any("pivot_probe" in t for t in g.detail["requirements"]["R4"]["tests"])


def test_g7_requirement_without_test(pair, tmp_path):
    src = open(pair.graders["A"]).read()
    src = src.replace("test_new__R4__pivot_probe", "test_new__R3__pivot_probe")
    (tmp_path / "test_A.py").write_text(src)
    g = trace.g7_trace(pair, "A", g6_result({"m1": "R1", "m2": "R2", "m3": "R3"}))
    assert not g.passed
    assert "R4" in g.detail["missing_tests"] and "R4" in g.detail["missing_kills"]


def test_g7_requirement_without_killed_mutant(pair):
    g = trace.g7_trace(pair, "A", g6_result({"m1": "R1", "m2": "R2", "m4": "R4"}))
    assert not g.passed
    assert g.detail["missing_kills"] == ["R3"] and g.detail["missing_tests"] == []


def test_g7_uncited_test(pair, tmp_path):
    src = open(pair.graders["A"]).read() + "\n\ndef test_extra():\n    assert True\n"
    (tmp_path / "test_A.py").write_text(src)
    g = trace.g7_trace(pair, "A", g6_result({"m1": "R1", "m2": "R2", "m3": "R3", "m4": "R4"}))
    assert not g.passed
    assert g.detail["uncited_tests"] == ["test_extra"]


def test_g6_equivalent_survivor_is_logged_not_counted(fake_runs, pair, monkeypatch):
    fake_runs.update({
        "m_R1.patch": TestRun([], {T + "test_new__R1__x": "assertion"}, "l"),
        "m_R3.patch": TestRun([T + "test_new__R1__x", T + "test_new__R3__y"], {}, "l"),
    })
    monkeypatch.setattr(mutants.search, "diff_search", lambda *a, **k: [])  # nothing tells it apart
    g = mutants.g6_mutants(pair, "A", [mutant("R1"), mutant("R3")])
    assert g.passed and g.detail["survivors"] == []
    assert list(g.detail["equivalent"]) == ["m_R3.patch"]


def _one_survivor(fake_runs):
    fake_runs.update({
        "m_R1.patch": TestRun([], {T + "test_new__R1__x": "assertion"}, "l"),
        "m_R4.patch": TestRun([T + "test_new__R1__x", T + "test_new__R4__y"], {}, "l"),
    })
    return [mutant("R1"), mutant("R4")]


def test_g6_cosmetic_survivor_is_equivalent_under_the_ticket(fake_runs, pair, monkeypatch):
    """Heet's case: the only difference is the order of option names in the message."""
    monkeypatch.setattr(mutants.search, "diff_search", lambda *a, **k: [COSMETIC_FINDING])
    g = mutants.g6_mutants(pair, "A", _one_survivor(fake_runs))
    assert g.passed and g.detail["survivors"] == []
    assert "meets everything the ticket requires" in g.detail["equivalent"]["m_R4.patch"]
    check = g.detail["survivor_checks"]["m_R4.patch"]
    assert check["verdict"] == "equivalent" and check["invocation"]["argv"] == ["--yaml", "--json"]


def test_g6_real_gap_stays_a_survivor_with_its_case(fake_runs, pair):
    g = mutants.g6_mutants(pair, "A", _one_survivor(fake_runs))
    assert not g.passed and g.detail["survivors"] == ["m_R4.patch"] and g.detail["equivalent"] == {}
    check = g.detail["survivor_checks"]["m_R4.patch"]
    assert check["verdict"] == "gap" and "outcome.exit_code == 2" in check["mutant_failed"]


def test_g6_unclear_survivor_is_not_excused(fake_runs, pair, monkeypatch):
    bad_ref = Finding(Invocation(["--json", "--yaml"]), Outcome(0, "fmt=yaml"), Outcome(1, "boom"))
    monkeypatch.setattr(mutants.search, "diff_search", lambda *a, **k: [bad_ref])
    g = mutants.g6_mutants(pair, "A", _one_survivor(fake_runs))
    assert not g.passed and g.detail["survivors"] == ["m_R4.patch"]
    assert g.detail["survivor_checks"]["m_R4.patch"]["verdict"] == "unclear"


def test_g7_requirement_covered_only_by_equivalent_mutant(pair):
    reqs = [r.id for r in pair.contracts["A"].requirements]
    g6 = GateResult("G6", True, {"killed": {f"m_{r}.patch": ["t"] for r in reqs[1:]},
                                 "equivalent": {f"m_{reqs[0]}.patch": "no distinguishing input"},
                                 "mutant_requirements": {f"m_{r}.patch": r for r in reqs}})
    g = trace.g7_trace(pair, "A", g6)
    assert reqs[0] not in g.detail["missing_kills"]
    assert g.detail["covered_by_equivalent_mutant"] == [reqs[0]]
