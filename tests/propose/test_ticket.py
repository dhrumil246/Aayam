"""Unit tests for Markdown ticket rendering."""
import copy
from pathlib import Path

from factory.propose.ticket import render_ticket
from factory.schema import Contract, Seed, load

GOLDEN = Path(__file__).resolve().parents[2] / "fixtures" / "golden"


def test_ticket_hides_twin():
    seed = load(Seed, GOLDEN / "seed.json")
    a = load(Contract, GOLDEN / "contract_A.json")
    b = load(Contract, GOLDEN / "contract_B.json")
    rendered = render_ticket(a, seed)
    assert seed.pair_id not in rendered
    assert "twin" not in rendered.lower()
    assert b.pivot().text not in rendered


def test_ticket_open_items_section():
    seed = load(Seed, GOLDEN / "seed.json")
    a = load(Contract, GOLDEN / "contract_A.json")
    rendered = render_ticket(a, seed)
    assert "## Left to you" in rendered
    for item in a.open_items:
        assert item in rendered

    a_empty = copy.deepcopy(a)
    a_empty.open_items = []
    rendered_empty = render_ticket(a_empty, seed)
    assert "## Left to you" in rendered_empty
    assert "Nothing is left open" in rendered_empty


def test_ticket_golden_snapshot():
    seed = load(Seed, GOLDEN / "seed.json")
    a = load(Contract, GOLDEN / "contract_A.json")
    b = load(Contract, GOLDEN / "contract_B.json")
    assert render_ticket(a, seed) == (GOLDEN / "ticket_A.md").read_text(encoding="utf-8")
    assert render_ticket(b, seed) == (GOLDEN / "ticket_B.md").read_text(encoding="utf-8")


def test_ticket_background_is_the_sides_own_reason_only():
    """seed.feature is written with policy A; it must not reach B's ticket (it contradicted B's rules)."""
    seed = load(Seed, GOLDEN / "seed.json")
    seed.feature = "Add a `cap` parameter to click.Option that raises a UsageError when exceeded."
    rendered = render_ticket(load(Contract, GOLDEN / "contract_B.json"), seed)
    assert "UsageError" not in rendered.split("## Requirements")[0]
    assert seed.reason_b.strip() in rendered and seed.reason_a.strip() not in rendered


def test_ticket_title_keeps_dotted_names_whole():
    from factory.propose.ticket import _title_from_feature
    assert _title_from_feature("A new `xor_group` parameter on `click.Option` that links options.") == \
        "A new `xor_group` parameter on `click.Option`"
    assert _title_from_feature("Introduce a 'max_count' parameter on click.Option (for count=True), raising.") == \
        "Introduce a 'max_count' parameter on click.Option"


def test_ticket_naming_a_policy_is_refused():
    import pytest
    seed = load(Seed, GOLDEN / "seed.json")
    seed.reason_a = "Unlike Policy B, this fails fast."
    with pytest.raises(ValueError, match="policy"):
        render_ticket(load(Contract, GOLDEN / "contract_A.json"), seed)
