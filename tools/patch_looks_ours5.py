"""ours5 = ours4 with the autopilot off (= ours2 + controller counters) + programs without a CODE: label are run.

    .venv/bin/python tools/patch_looks_ours5.py     kaggle/looks_v27_notebook.ipynb -> kaggle/looks_ours5_notebook.ipynb

Applies everything in tools/patch_looks_ours4.py (the shooter autopilot stays in the code but is OFF unless
GGA_AUTOPILOT=1; its prompt lines are only added when it is on), then:

6. OURS_CODEFIX (GGA_CODEFIX, default on). The diagnosis run (docs/JOURNAL.md entry 63) found that on Space Huggers
   the coach wrote a controller (a ```python block with def control) in 28 of 29 replies but never put the CODE: label
   above it. The agent only read code after CODE:, so all 28 were dropped without a trace: no start, no reject, no
   note to the coach. Now, when a reply has no CODE: line but does contain def control, the code block holding it is
   read as the CODE field. Counted in OURS_STATS as code_nolabel.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patch_looks_ours4 as ours4  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "kaggle/looks_v27_notebook.ipynb"
OUT = ROOT / "kaggle/looks_ours5_notebook.ipynb"
replace_once = ours4.replace_once

FLAG_ANCHOR = "print('ours4: shooter autopilot', OURS_AUTOPILOT)\n"
FLAG = """OURS_CODEFIX = os.environ.get('GGA_CODEFIX', '1') == '1'   # ADDED BY US (ours5): run code that lacks the CODE: label
print('ours5: code without CODE: label', OURS_CODEFIX)
"""

ADVICE_OLD = """        m = re.search(r'(?im)^[ \\t*#]*CODE[ \\t*]*:', out)
        if not m:
            return
        rest = out[m.end():]
"""
ADVICE_NEW = """        m = re.search(r'(?im)^[ \\t*#]*CODE[ \\t*]*:', out)
        if m:
            rest = out[m.end():]
        elif OURS_CODEFIX and 'def control' in out:   # ADDED BY US (ours5): a controller with no CODE: label
            i = out.find('def control')
            f = out.rfind('```', 0, i)
            rest = out[f:] if f >= 0 else out[i:]
            OURS_STATS['code_nolabel'] = OURS_STATS.get('code_nolabel', 0) + 1
        else:
            return
"""


def patch_agent(code: str) -> str:
    code = ours4.patch_agent(code)
    code = replace_once(code, FLAG_ANCHOR, FLAG_ANCHOR + FLAG)
    code = replace_once(code, ADVICE_OLD, ADVICE_NEW)
    return code


def main() -> None:
    nb = json.loads(SRC.read_text())
    cells = [c for c in nb["cells"] if c["cell_type"] == "code" and "class QwenAgent" in "".join(c["source"])]
    if len(cells) != 1:
        sys.exit(f"expected one agent cell, found {len(cells)}")
    cells[0]["source"] = patch_agent("".join(cells[0]["source"])).splitlines(keepends=True)
    nb["cells"].insert(0, {"cell_type": "markdown", "metadata": {}, "source": [
        "# Looks + our fixes v5 (private copy)\n", "\n",
        "goodpjw2008's GGA notebook version 27 (B2 + B19 looks, Apache 2.0), plus changes by us: the coach is asked "
        "again soon after a scene change (GGA_REPLAN), OBJECTS names may end in digits (GGA_OBJFIX), the looks "
        "tracker finds an object again by shape when its colour changes and retries a rough box (GGA_LOOKFIX), and "
        "a controller the coach writes without the CODE: label is still run (GGA_CODEFIX). A shooter autopilot is "
        "in the code but off (GGA_AUTOPILOT=1 turns it on). Set any flag to 0 for the original behaviour."]})
    OUT.write_text(json.dumps(nb, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
