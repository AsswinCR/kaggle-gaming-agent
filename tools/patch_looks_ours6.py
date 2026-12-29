"""ours6 = ours5 + the coach's examples show the CODE: label + a running controller plays at least 30 s.

    .venv/bin/python tools/patch_looks_ours6.py     kaggle/looks_v27_notebook.ipynb -> kaggle/looks_ours6_notebook.ipynb

Applies everything in tools/patch_looks_ours5.py, then:

7. OURS_EXFIX (GGA_EXFIX, default on). Both example controllers in v27's coach prompt (CTL_COACH and the looks
   example _LOOK_EX) start with `def control(s):` and no `CODE:` line above it, and the coach copies them: on Space
   Huggers 28 of 29 replies had code without the label (journal 63, 65). The examples now show `CODE:`.
8. OURS_KEEPMIN (GGA_KEEPMIN, default on). Journal 67: 85 times in 28 games the coach replaced a controller that was
   still running after less than 20 s, so most programs were never given time to show whether they work. Now a new
   controller does not replace a running one that started less than CTL_KEEP_MIN_S (30 s) ago. The coach is told
   ("CONTROLLER: ... (your newer controller was not started ...)"), and its prompt says so. A controller that has
   stopped (frozen screen, scene change, errors, CODE: none, DONE) is replaced at once, as before. Counted in
   OURS_STATS as code_held.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patch_looks_ours4 as ours4  # noqa: E402
import patch_looks_ours5 as ours5  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "kaggle/looks_v27_notebook.ipynb"
OUT = ROOT / "kaggle/looks_ours6_notebook.ipynb"
replace_once = ours4.replace_once

FLAG_ANCHOR = "print('ours5: code without CODE: label', OURS_CODEFIX)\n"
FLAG = """OURS_EXFIX = os.environ.get('GGA_EXFIX', '1') == '1'       # ADDED BY US (ours6): the prompt examples show CODE:
OURS_KEEPMIN = os.environ.get('GGA_KEEPMIN', '1') == '1'   # ADDED BY US (ours6): a running controller plays >= 30 s
CTL_KEEP_MIN_S = 30.0
print('ours6: examples show CODE:', OURS_EXFIX, '| keep a running controller', OURS_KEEPMIN, CTL_KEEP_MIN_S, 's')
"""

# --- 7. the examples in the coach's prompt -----------------------------------------------------------------
COACH_ANCHOR = "\nCTL_COACH = \"\\nFast real-time games"
COACH_FIX = """
if OURS_EXFIX:   # ADDED BY US (ours6): the example shows the CODE: label the reply format asks for
    assert CTL_COACH.count('keep a distance):\\ndef control(s):') == 1, 'ours6 CTL_COACH example'
    CTL_COACH = CTL_COACH.replace('keep a distance):\\ndef control(s):', 'keep a distance):\\nCODE:\\ndef control(s):')
if OURS_KEEPMIN:   # ADDED BY US (ours6): tell the coach a running controller gets 30 s
    assert CTL_COACH.count('\\nCODE: keep keeps the running controller') == 1, 'ours6 CTL_COACH keep'
    CTL_COACH = CTL_COACH.replace('\\nCODE: keep keeps the running controller',
                                  '\\nA running controller plays at least 30 s before a new one replaces it, so let it '
                                  'play, then judge it by the score. CODE: keep keeps the running controller')
"""
LOOK_ANCHOR = "def looks_prompt(p):\n"
LOOK_FIX = """if OURS_EXFIX:   # ADDED BY US (ours6): the looks example shows the CODE: label too
    assert _LOOK_EX.count('230\\ndef control(s):') == 1, 'ours6 _LOOK_EX'
    _LOOK_EX = _LOOK_EX.replace('230\\ndef control(s):', '230\\nCODE:\\ndef control(s):')


"""

# --- 8. keep a running controller for 30 s -----------------------------------------------------------------
START_OLD = """        self.ctl = Controller(fn, code, el)
        OURS_STATS['ctl_code'] = OURS_STATS.get('ctl_code', 0) + 1   # ADDED BY US (ours4)
"""
START_NEW = """        c = self.ctl
        if (OURS_KEEPMIN and c is not None and c.on and not isinstance(c.fn, Autopilot)
                and el - c.t0 < CTL_KEEP_MIN_S):   # ADDED BY US (ours6): let the running controller play 30 s
            OURS_STATS['code_held'] = OURS_STATS.get('code_held', 0) + 1
            c.renewed = el
            self.ctl_hold = (el, f'your newer controller was not started: this one began {el - c.t0:.0f} s ago and '
                                 f'plays at least {CTL_KEEP_MIN_S:.0f} s; send the new one again after that if it is better')
            self.ctl_events.append(f'hold {el:.1f}s: the running one is {el - c.t0:.0f}s old\\n{code[:1500]}')
            return
        self.ctl_hold = None
        self.ctl = Controller(fn, code, el)
        OURS_STATS['ctl_code'] = OURS_STATS.get('ctl_code', 0) + 1   # ADDED BY US (ours4)
"""
SHOW_OLD = """            parts.append('CONTROLLER: ' + self.ctl.status(el) + '\\n' + self.ctl.src)
"""
SHOW_NEW = """            _h = getattr(self, 'ctl_hold', None)   # ADDED BY US (ours6): say the newer controller was held
            _h = _h[1] if OURS_KEEPMIN and _h and el - _h[0] < 20 else ''
            parts.append('CONTROLLER: ' + self.ctl.status(el) + (f' ({_h})' if _h else '') + '\\n' + self.ctl.src)
"""


def patch_agent(code: str) -> str:
    code = ours5.patch_agent(code)
    code = replace_once(code, FLAG_ANCHOR, FLAG_ANCHOR + FLAG)
    i = code.index(COACH_ANCHOR)
    j = code.index("\n", i + 1)                       # the end of the one-line CTL_COACH = "..." statement
    assert code.count(COACH_ANCHOR) == 1
    code = code[:j + 1] + COACH_FIX + code[j + 1:]
    code = replace_once(code, LOOK_ANCHOR, LOOK_FIX + LOOK_ANCHOR)
    code = replace_once(code, START_OLD, START_NEW)
    code = replace_once(code, SHOW_OLD, SHOW_NEW)
    return code


def main() -> None:
    nb = json.loads(SRC.read_text())
    cells = [c for c in nb["cells"] if c["cell_type"] == "code" and "class QwenAgent" in "".join(c["source"])]
    if len(cells) != 1:
        sys.exit(f"expected one agent cell, found {len(cells)}")
    cells[0]["source"] = patch_agent("".join(cells[0]["source"])).splitlines(keepends=True)
    nb["cells"].insert(0, {"cell_type": "markdown", "metadata": {}, "source": [
        "# Looks + our fixes v6 (private copy)\n", "\n",
        "goodpjw2008's GGA notebook version 27 (B2 + B19 looks, Apache 2.0), plus changes by us: the coach is asked "
        "again soon after a scene change (GGA_REPLAN), OBJECTS names may end in digits (GGA_OBJFIX), the looks "
        "tracker finds an object again by shape when its colour changes and retries a rough box (GGA_LOOKFIX), a "
        "controller the coach writes without the CODE: label is still run (GGA_CODEFIX), the coach's example "
        "controllers show the CODE: label (GGA_EXFIX), and a running controller plays at least 30 s before a new one "
        "replaces it (GGA_KEEPMIN). A shooter autopilot is in the code but off (GGA_AUTOPILOT=1 turns it on). Set "
        "any flag to 0 for the original behaviour."]})
    OUT.write_text(json.dumps(nb, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
