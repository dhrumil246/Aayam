"""Summarise Harbor runs into markdown. usage: python harbor_summary.py <scratch dir> > harbor_validation.md"""
import json
import sys
from pathlib import Path

s = Path(sys.argv[1])


def reward(job: Path):
    files = list(job.glob("*/*/verifier/reward.txt"))
    return float(files[0].read_text()) if files else None


def report(job: Path):
    files = list(job.glob("*/*/verifier/report.json"))
    return json.loads(files[0].read_text()) if files else {}


tasks = sorted(p.name for p in (s / "hruns").glob("nop-*") if p.is_dir())
print("## nop and oracle (the rules' validation)\n")
print("`harbor run -p tasks/<task> -a nop|oracle -k 1 -o <out> --no-delete -y`, Harbor 0.25.0, Docker.\n")
print("| Task | fail_to_pass | pass_to_pass | nop | oracle |\n|---|---:|---:|---:|---:|")
for n in tasks:
    t = n[len("nop-"):]
    r = report(s / "hruns" / f"oracle-{t}")
    print(f"| {t} | {len(r.get('fail_to_pass', {}))} | {r.get('pass_to_pass_total', '?')} | "
          f"{reward(s / 'hruns' / n)} | {reward(s / 'hruns' / f'oracle-{t}')} |")

exp_file = s / "hx_expected.json"
if exp_file.exists() and (s / "hxruns").exists():
    expected = json.loads(exp_file.read_text())
    got = {}
    for f in (s / "hxruns").glob("*/*/verifier/reward.txt"):
        task_path = json.loads((f.parent.parent / "config.json").read_text())["task"]["path"]
        got[Path(task_path.replace("\\", "/")).name] = float(f.read_text())
    print("\n## Every recorded patch through Harbor's verifier\n")
    print("Each mutant, held-out and solver patch was put in `solution/` and run with `-a oracle`. "
          "\"Factory\" is what the factory's own grading recorded for that patch.\n")
    print("| Task | Patch | Kind | Factory verdict | Factory: all feature tests pass | Harbor reward | Agree |")
    print("|---|---|---|---|---|---:|---|")
    agree = 0
    for name, e in sorted(expected.items()):
        task, patch = name.split("__", 1)
        r = got.get(name)
        ok = r is not None and (r == 1.0) == e["factory_all_feature_pass"]
        agree += ok
        print(f"| {task} | {patch} | {e['kind']} | {e['verdict'] or '-'} | "
              f"{'yes' if e['factory_all_feature_pass'] else 'no'} | {f"{r:.2f}" if r is not None else "missing"} | "
              f"{'yes' if ok else '**no**'} |")
    print(f"\nAgreement: {agree}/{len(expected)}.")
