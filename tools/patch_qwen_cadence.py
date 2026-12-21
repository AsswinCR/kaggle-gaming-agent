"""Phase B: the coach plans every 10 s instead of 15 s, in the Qwen stack notebook. One change only.

    .venv/bin/python tools/patch_qwen_cadence.py    kaggle/qwen_solvers_notebook.ipynb -> kaggle/qwen_cadence_notebook.ipynb

Built on plain Qwen + scripts (NOT on the score tracker), so each change is measured against the same baseline.
The value comes from GGA_PLAN_EVERY_S (default 10 here; 15 is the original).

We leave COACH_STALE_S (75 s) alone for now: lowering it would throw away coach replies that take longer than that,
and we don't yet know how long replies take. The score-tracker run's log prints coach timing, so we decide after it.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "kaggle/qwen_solvers_notebook.ipynb"
OUT = ROOT / "kaggle/qwen_cadence_notebook.ipynb"
OLD = "PLAN_EVERY_S=15.0,"
NEW = "PLAN_EVERY_S=float(os.environ.get('GGA_PLAN_EVERY_S', '10')),  # CHANGED BY US (Phase B), was 15.0\n                 "


def main() -> None:
    nb = json.loads(SRC.read_text())
    hits = [c for c in nb["cells"] if c["cell_type"] == "code" and OLD in "".join(c["source"])]
    if len(hits) != 1 or "".join(hits[0]["source"]).count(OLD) != 1:
        sys.exit("expected the PLAN_EVERY_S=15.0 setting exactly once")
    src = "".join(hits[0]["source"])
    hits[0]["source"] = src.replace(OLD, NEW).splitlines(keepends=True)
    nb["cells"][0]["source"] = [
        "# Qwen stack, coach every 10 s (private copy)\n", "\n",
        "ozertuu's GGA Agent 0.429+ (version 22, Apache 2.0) with the public sample-game solvers, plus ONE change "
        "by us: the background coach plans every 10 s instead of 15 s (GGA_PLAN_EVERY_S)."]
    OUT.write_text(json.dumps(nb, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
