"""ours7 = ours6 with the 30 s hold OFF: ours5 + only the coach's examples showing the CODE: label.

    .venv/bin/python tools/patch_looks_ours7.py     kaggle/looks_v27_notebook.ipynb -> kaggle/looks_ours7_notebook.ipynb

ours6 (journal 68) changed two things at once and scored 0.351, well below ours5's 0.378 (repeats agree within about
0.002). ours7 keeps the example fix (GGA_EXFIX, on) and turns the 30 s hold (GGA_KEEPMIN) off by default, so its
score tells us which of the two changes did the damage. All code is ours6's; only the KEEPMIN default changes.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patch_looks_ours6 as ours6  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "kaggle/looks_v27_notebook.ipynb"
OUT = ROOT / "kaggle/looks_ours7_notebook.ipynb"
replace_once = ours6.replace_once

KEEP_OLD = "OURS_KEEPMIN = os.environ.get('GGA_KEEPMIN', '1') == '1'"
KEEP_NEW = "OURS_KEEPMIN = os.environ.get('GGA_KEEPMIN', '0') == '1'"
PRINT_ANCHOR = "CTL_KEEP_MIN_S, 's')\n"
PRINT_NEW = "print('ours7: ours6 with the 30 s hold off by default (ours6 scored 0.351)')   # ADDED BY US (ours7)\n"


def patch_agent(code: str) -> str:
    code = ours6.patch_agent(code)
    code = replace_once(code, KEEP_OLD, KEEP_NEW)
    code = replace_once(code, PRINT_ANCHOR, PRINT_ANCHOR + PRINT_NEW)
    return code


def main() -> None:
    nb = json.loads(SRC.read_text())
    cells = [c for c in nb["cells"] if c["cell_type"] == "code" and "class QwenAgent" in "".join(c["source"])]
    if len(cells) != 1:
        sys.exit(f"expected one agent cell, found {len(cells)}")
    cells[0]["source"] = patch_agent("".join(cells[0]["source"])).splitlines(keepends=True)
    nb["cells"].insert(0, {"cell_type": "markdown", "metadata": {}, "source": [
        "# Looks + our fixes v7 (private copy)\n", "\n",
        "goodpjw2008's GGA notebook version 27 (B2 + B19 looks, Apache 2.0), plus changes by us: the coach is asked "
        "again soon after a scene change (GGA_REPLAN), OBJECTS names may end in digits (GGA_OBJFIX), the looks "
        "tracker finds an object again by shape when its colour changes and retries a rough box (GGA_LOOKFIX), a "
        "controller the coach writes without the CODE: label is still run (GGA_CODEFIX), and the coach's example "
        "controllers show the CODE: label (GGA_EXFIX). A 30 s minimum for a running controller (GGA_KEEPMIN=1) and "
        "a shooter autopilot (GGA_AUTOPILOT=1) are in the code but off. Set any flag to 0 for the original "
        "behaviour."]})
    OUT.write_text(json.dumps(nb, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
