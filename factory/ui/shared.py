"""Pair picker shared by every page of the one-app UI. Owner: Urja.

`main.py` calls `pair_picker()` once per run; pages call `current_pair()`.
The chosen pair's name lives in `st.session_state["pair_key"]`.
"""
from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from factory import adapter_click
from factory.schema import Contract, GateResult, Invocation, Pair, Patch, RepoPin, Requirement, Seed, load

KEY = "pair_key"
PAGES: dict = {}  # url_path -> st.Page, filled by main.py through register_pages()
GOLDEN_NAME = "golden: conflict-format-flags"
GOLDEN = adapter_click.ROOT / "fixtures" / "golden"
PACKAGES = adapter_click.ROOT / "packages"


def golden_pair() -> Pair:
    seed = json.loads((GOLDEN / "seed.json").read_text(encoding="utf-8"))
    return Pair(seed=Seed(**{k: seed[k] for k in Seed.__dataclass_fields__}), pin=adapter_click.PIN,
                contracts={s: load(Contract, GOLDEN / f"contract_{s}.json") for s in "AB"},
                tickets={s: (GOLDEN / f"ticket_{s}.md").read_text(encoding="utf-8") for s in "AB"},
                references={s: Patch(str(GOLDEN / f"ref_{s}.patch"), "reference", side=s) for s in "AB"},
                graders={s: str(GOLDEN / "graders" / f"test_{s}.py") for s in "AB"},
                status="accepted")


def packaged_pair(pair_id: str, packages: Path = PACKAGES) -> Pair:
    """An exported pair rebuilt from its two task packages.

    A package keeps the ticket, the reference patch, the demo app, the probe and
    the pivot rule, but not the full contract: `grammar` is empty, so automatic
    search is unavailable for these pairs.
    """
    metas, tickets, refs = {}, {}, {}
    for s in "AB":
        pkg = packages / f"click-{pair_id}-{s}"
        metas[s] = json.loads((pkg / "evaluator" / "meta.json").read_text(encoding="utf-8"))
        tickets[s] = (pkg / "task.md").read_text(encoding="utf-8")
        refs[s] = Patch(str(pkg / "evaluator" / "solution.patch"), "reference", side=s)
    a = metas["A"]
    contracts = {s: Contract(pair_id=pair_id, side=s, family=m["family"],
                             requirements=[Requirement(**m["pivot_clause"])], open_items=[], public_api="",
                             demo_app=m["demo_app"], grammar={}, probe=Invocation(**m["probe"]))
                 for s, m in metas.items()}
    return Pair(seed=Seed(pair_id=pair_id, family=a["family"], feature="",
                          policy_a=metas["A"]["pivot_clause"]["text"], policy_b=metas["B"]["pivot_clause"]["text"],
                          reason_a="", reason_b=""),
                pin=RepoPin(**a["pin"]), contracts=contracts, tickets=tickets, references=refs,
                graders={s: str(packages / f"click-{pair_id}-{s}" / "evaluator" / "tests" / "test_feature.py")
                         for s in "AB"},
                gates=_package_gates(metas),
                status="accepted")


def _package_gates(metas: dict[str, dict]) -> list[GateResult]:
    """Side A's package carries the shared gates and A's own; take only B's own gates from B."""
    rows = [g for g in metas["A"]["gates"]] + [g for g in metas["B"]["gates"] if g["detail"].get("side") == "B"]
    return [GateResult(g["gate"], g["passed"], g.get("detail", {})) for g in rows]


def load_pairs(packages: Path = PACKAGES) -> dict[str, Pair]:
    """The golden pair, then the exported (accepted) pairs, then any other saved run with both references."""
    found = {GOLDEN_NAME: golden_pair()}
    for meta in sorted(packages.glob("click-*-A/evaluator/meta.json")):
        pid = json.loads(meta.read_text(encoding="utf-8"))["pair_id"]
        try:
            found[pid] = packaged_pair(pid, packages)
        except (OSError, KeyError, TypeError, ValueError):  # half-exported pair: skip it
            continue
    runs = []
    for p in sorted(adapter_click._runs().glob("*/pair.json")):
        if p.parent.name in found:
            continue
        try:
            pair = load(Pair, p)
        except Exception:  # a half-written run must not take the app down
            continue
        if set(pair.references) == {"A", "B"} and set(pair.contracts) == {"A", "B"}:
            runs.append((p.parent.name, pair))
    runs.sort(key=lambda r: (r[1].status != "accepted", r[0]))
    found.update(runs)
    return found


@st.cache_resource(show_spinner=False, ttl=60)
def _pairs() -> dict[str, Pair]:
    return load_pairs()


def pair_names() -> list[str]:
    return list(_pairs())


def pair_picker() -> None:
    names = pair_names()
    if st.session_state.get(KEY) not in names:
        st.session_state[KEY] = names[0]
    st.sidebar.selectbox("Feature to explore", names, key=KEY, format_func=pair_label,
                         help="Each choice is one feature with its two twin tickets. Every page shows the one "
                              "you pick here.")


def pair_label(name: str) -> str:
    """What a visitor sees in the picker: the new setting and what kind of rule it is."""
    from factory.ui.explain import program_options
    pair = _pairs()[name]
    new = [k for o in program_options(pair.contracts["A"].demo_app) for k in o.new]
    kind = FAMILY_WORDS.get(pair.seed.family, pair.seed.family)
    label = f"{new[0]} · {kind}" if new else name
    return f"{label} (example)" if name == GOLDEN_NAME else label


FAMILY_WORDS = {"conflict": "options that clash", "precedence": "which setting wins",
                "repetition": "repeat limits", "validation": "input checks", "lifecycle": "setup and cleanup",
                "deprecation": "deprecated options", "retry": "retries"}


def load_pair(name: str) -> Pair:
    return _pairs()[name]


def current_pair() -> Pair:
    pairs = _pairs()
    return pairs.get(st.session_state.get(KEY), pairs[GOLDEN_NAME])


def register_pages(pages: list) -> None:
    """main.py passes its st.Page objects here so pages can link to each other in the same session."""
    PAGES.update({p.url_path: p for p in pages})


def page_link(url_path: str, label: str, icon: str | None = None) -> None:
    """A link to another page by its url_path; keeps the session (and the chosen pair) when it can."""
    if url_path in PAGES:
        st.page_link(PAGES[url_path], label=label, icon=icon)
    else:  # main.py hasn't registered its pages: a plain link still gets there, in a fresh session
        st.markdown(f'<a href="./{url_path}" target="_self">{icon or ""} {label}</a>', unsafe_allow_html=True)
