import json
from pathlib import Path

from factory.ui import shared


def test_golden_pair_loads_offline():
    pair = shared.golden_pair()
    assert pair.status == "accepted"
    assert set(pair.contracts) == set(pair.references) == {"A", "B"}
    assert pair.contracts["A"].pivot().text != pair.contracts["B"].pivot().text


def test_golden_first_then_accepted_runs(tmp_path, monkeypatch):
    golden = shared.golden_pair()
    for name, status in [("b-draft", "rejected"), ("c-ok", "accepted"), ("a-ok", "accepted")]:
        (tmp_path / name).mkdir()
        from dataclasses import asdict, replace
        (tmp_path / name / "pair.json").write_text(json.dumps(asdict(replace(golden, status=status))))
    (tmp_path / "broken").mkdir()
    (tmp_path / "broken" / "pair.json").write_text("{not json")
    monkeypatch.setenv("FACTORY_RUNS", str(tmp_path))
    assert list(shared.load_pairs(packages=tmp_path / "none")) == [shared.GOLDEN_NAME, "a-ok", "c-ok", "b-draft"]


def test_exported_pairs_load_from_packages():
    pairs = shared.load_pairs()
    names = list(pairs)
    assert names[0] == shared.GOLDEN_NAME
    assert "conflict-xor-group" in names
    p = pairs["conflict-xor-group"]
    assert p.status == "accepted" and not p.contracts["A"].grammar
    for s in "AB":
        assert p.contracts[s].pivot().pivot
        assert p.tickets[s].strip()
        assert Path(p.references[s].path).is_file()
    assert p.contracts["A"].pivot().text != p.contracts["B"].pivot().text
