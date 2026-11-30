"""Worker loop inside the sandbox: one JSON request per line in, one JSON outcome per line out.

The demo app is re-executed for every call, so no state carries between calls.
"""
import json
import sys
import traceback

from click.testing import CliRunner

SOURCE = open("/demo/app.py").read()
out = sys.stdout

for line in sys.stdin:
    req = json.loads(line)
    try:
        ns = {"__name__": "demo_app"}
        exec(compile(SOURCE, "demo_app.py", "exec"), ns)
        r = CliRunner().invoke(ns["cli"], req["argv"], env=req.get("env") or None, input=req.get("input"))
        exc = r.exception
        crashed = exc is not None and not isinstance(exc, SystemExit)
        output = r.output
        if crashed:  # say what went wrong; the last line only, so outcomes don't differ on line numbers
            output += traceback.format_exception_only(exc)[-1]
        res = {"exit_code": r.exit_code, "output": output,
               "exception_type": type(exc).__name__ if crashed else None}
    except Exception as e:  # demo app itself failed to load
        res = {"exit_code": -1, "output": traceback.format_exc(), "exception_type": type(e).__name__}
    out.write(json.dumps(res) + "\n")
    out.flush()
