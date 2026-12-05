"""Recompute the website's run figures from runs/ and write them into index.html's DATA.runs.

Usage (repo root): python demo/web/refresh_data.py [--tests N]
Keeps the site honest: every attempt, acceptance, rejection reason and dollar comes from runs/.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGE = Path(__file__).with_name("index.html")
LABELS = {"G9": "Realism (G9)", "contracts": "Contract checks", "G6": "Mutants survived (G6)", "G8": "Novelty (G8)",
          "G7": "Traceability (G7)", "G2": "Pass-after (G2)", "G5": "Twin separation (G5)", "G5s": "Shared-clause search (G5s)",
          "G6h": "Held-out check (G6h)", "expectations": "Twins expect the same", "references": "Reference patches",
          "heldout": "Held-out patches (stage error)", "graders": "Hidden tests (stage error)"}


def figures(runs: Path, tests: int) -> dict:
    pairs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(runs.glob("*/pair.json"))]
    status = Counter(p["status"] for p in pairs)
    reasons = Counter((p.get("reject_reason") or "").split(":")[0] for p in pairs if p["status"] == "rejected")
    costs = runs / "costs.jsonl"
    rows = [json.loads(line) for line in costs.read_text().splitlines() if line.strip()] if costs.exists() else []
    return {"attempted": len(pairs), "accepted": status["accepted"], "inProgress": status["draft"], "calls": len(rows),
            "usd": round(sum(r.get("usd", 0) for r in rows), 2), "tests": tests,
            "rejected": [[LABELS.get(k, k), n] for k, n in reasons.most_common()]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tests", type=int, default=262, help="fast-suite pass count to show")
    data = figures(ROOT / "runs", ap.parse_args().tests)
    page = PAGE.read_text(encoding="utf-8")
    block = f"runs: {json.dumps(data, ensure_ascii=False)},"
    page, n = re.subn(r"runs: \{.*?\]\]\s*\},", block, page, count=1, flags=re.S)  # matches hand-typed and generated spacing
    if n != 1:
        raise SystemExit("couldn't find the DATA.runs block in index.html")
    PAGE.write_text(page, encoding="utf-8")
    print(block)


if __name__ == "__main__":
    main()
