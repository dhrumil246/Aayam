"""Cross-check: run every recorded patch through Harbor's own verifier as a stand-in oracle.

usage: python harbor_crosscheck.py <repo root> <out dataset dir>
Writes one task copy per patch (solution.patch replaced) plus expected.json: what the factory's
evidence says each patch should get (1.0 = every feature test passes; "<1" otherwise).
"""
import json
import shutil
import sys
from pathlib import Path

root, out = Path(sys.argv[1]), Path(sys.argv[2])
shutil.rmtree(out, ignore_errors=True)
expected = {}
for task in sorted((root / "tasks").iterdir()):
    ev = root / "packages" / task.name / "evaluator"
    meta = json.loads((ev / "meta.json").read_text())
    verdicts = {}
    for g in meta["gates"]:
        if g["gate"] == "G6":
            verdicts.update({Path(k.replace("\\", "/")).name: "equivalent" for k in g["detail"].get("equivalent", {})})
        if g["gate"] == "G6h":
            verdicts.update({Path(k.replace("\\", "/")).name: v.get("verdict", v["kind"])
                             for k, v in g["detail"]["per_patch"].items()})
    grades = {**json.loads((ev / "evidence" / "mutants.json").read_text())["grades"],
              **{k: v["final"] for k, v in json.loads((ev / "evidence" / "heldout.json").read_text())["grades"].items()},
              **json.loads((ev / "evidence" / "solver.json").read_text())["grades"]}
    for sub in ("mutants", "heldout", "solver"):
        for patch in sorted((ev / "patches" / sub).glob("*.patch")):
            name = f"{task.name}__{patch.stem}".replace(".", "-")
            copy = out / name
            shutil.copytree(task, copy)
            (copy / "solution" / "solution.patch").write_bytes(patch.read_bytes().replace(b"\r\n", b"\n"))
            toml = (copy / "task.toml").read_text()
            (copy / "task.toml").write_bytes(toml.replace(f'"aayam/{task.name}"', f'"aayam/{name}"', 1).encode())
            g = grades.get(patch.name, {})
            expected[name] = {"kind": sub, "verdict": verdicts.get(patch.name, ""),
                              "factory_all_feature_pass": bool(g) and all(v == "passed" for v in g.values())}
(out.parent / f"{out.name}_expected.json").write_text(json.dumps(expected, indent=2))
print(len(expected), "patch tasks")
