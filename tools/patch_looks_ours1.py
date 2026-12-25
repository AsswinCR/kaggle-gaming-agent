"""Our first changes on the looks base: fast re-plan after a scene change, and the OBJECTS-name parser fix.

    .venv/bin/python tools/patch_looks_ours1.py     kaggle/looks_v27_notebook.ipynb -> kaggle/looks_ours1_notebook.ipynb

The base is goodpjw2008's "GGA | Many Versions, No Clear Gain" version 27 (B2 + B19 looks, Apache 2.0), our copy
"GGA looks test (goodpjw v27)", public 0.374 / 0.372. It is other people's code and stays out of git; this script is
ours, so the change itself is recorded here. See docs/JOURNAL.md entries 40-41.

1. OURS_REPLAN (GGA_REPLAN, default on). When the screen changes completely (title screen -> play, new level, game
   over), the coach reply already in flight describes the old screen and the agent drops its actions. The original
   code only asks again at once if 6 s have passed since the last request, checked on that one frame; otherwise
   the next request waits for the 15 s cycle. We remember the change and ask again as soon as the 6 s gap allows
   and no request is in flight. No new kind of action, no extra rate: the same 6 s minimum gap as before.
2. OURS_OBJ_FIX (GGA_OBJFIX, default on). `enemy1 300 180 340 230` was read as "enemy" with the box (1,300,180,340)
   -> wrong place. Names may now end in digits, and `enemy 1 300 180 340 230` (an index, then 4 numbers) becomes
   "enemy_1". Every form the old parser read correctly gives the same result.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "kaggle/looks_v27_notebook.ipynb"
OUT = ROOT / "kaggle/looks_ours1_notebook.ipynb"


def replace_once(text: str, old: str, new: str) -> str:
    if text.count(old) != 1:
        sys.exit(f"patch anchor found {text.count(old)} times, expected 1:\n{old}")
    return text.replace(old, new)


FLAGS = """
# ADDED BY US (kaggle_gaming_agent, ours1): see tools/patch_looks_ours1.py
OURS_REPLAN = os.environ.get('GGA_REPLAN', '1') == '1'    # ask the coach again soon after a scene change
OURS_OBJ_FIX = os.environ.get('GGA_OBJFIX', '1') == '1'   # OBJECTS names may end in digits
print('ours1: replan', OURS_REPLAN, '| objects-name fix', OURS_OBJ_FIX)
"""

OLD_PARSER_LOOP = """    for m in _OBJ.finditer(text or ''):
        n = _re.sub(r'\\s+', '_', m.group(1).strip().lower()).strip('_')
        a, b, c, d = (int(v) for v in m.groups()[1:])
"""
NEW_PARSER_LOOP = """    for m in (_OBJ2 if OURS_OBJ_FIX else _OBJ).finditer(text or ''):
        if OURS_OBJ_FIX:                                             # ADDED BY US
            n = _re.sub(r'[\\s\\-]+', '_', m.group(1).strip().lower()).strip('_')
            nums = [int(v) for v in _re.findall(r'\\d+', m.group(2))]
            if len(nums) == 5:                                       # 'enemy 1 300 180 340 230': index, then box
                n, nums = f'{n}_{nums[0]}', nums[1:]
            a, b, c, d = nums
        else:
            n = _re.sub(r'\\s+', '_', m.group(1).strip().lower()).strip('_')
            a, b, c, d = (int(v) for v in m.groups()[1:])
"""
OBJ2 = (
    "# ADDED BY US: names are words that start with a letter and may end in digits (enemy1, coin_2, red ghost);\n"
    "# then 4 numbers, or an index plus 4 numbers\n"
    "_OBJ2 = _re.compile(r\"([A-Za-z][A-Za-z0-9_]{0,23}(?:[ \\-][A-Za-z][A-Za-z0-9_]{0,23}){0,3})\\s*[=:\\-]?\\s*[\\[(<]?\\s*\"\n"
    "                    r\"((?:\\d{1,4}\\s*[, ]\\s*){3,4}\\d{1,4})\\s*[\\])>]?\")\n\n\n"
)


def patch_agent(code: str) -> str:
    code = replace_once(code, "OURS_LOOKS = True   # [ours B19]\n", "OURS_LOOKS = True   # [ours B19]\n" + FLAGS)
    # 2. parser
    code = replace_once(code, "\n\ndef look_names(text):\n", "\n\n" + OBJ2 + "def look_names(text):\n")
    code = replace_once(code, OLD_PARSER_LOOP, NEW_PARSER_LOOP)
    # 1. re-plan: per-game state
    code = replace_once(code, "        self.coach_reply_can_act = False\n        self.log = deque(maxlen=8)",
                        "        self.coach_reply_can_act = False\n"
                        "        self.replan_due = False                                      # ADDED BY US\n"
                        "        self.log = deque(maxlen=8)")
    # remember a scene change
    code = replace_once(code, "        if delta > BIG_CHANGE:\n            self.coach_reply_can_act = False\n",
                        "        if delta > BIG_CHANGE:\n            self.coach_reply_can_act = False\n"
                        "            if OURS_REPLAN and self.plan_t is not None:              # ADDED BY US\n"
                        "                self.replan_due = True\n")
    # ask again once the minimum gap allows
    code = replace_once(code, "                     or (self._looping() and since >= T('PLAN_MIN_GAP_S')))\n",
                        "                     or (self._looping() and since >= T('PLAN_MIN_GAP_S'))\n"
                        "                     or (OURS_REPLAN and self.replan_due and since >= T('PLAN_MIN_GAP_S')))  # ADDED BY US\n")
    # clear the flag when a request starts, and count the requests it caused
    code = replace_once(code, "            self.coach_reply_can_act = True\n            self.pending_plan = (",
                        "            if OURS_REPLAN and self.replan_due:                      # ADDED BY US\n"
                        "                OURS_STATS['replan'] = OURS_STATS.get('replan', 0) + 1\n"
                        "                self.replan_due = False\n"
                        "            self.coach_reply_can_act = True\n            self.pending_plan = (")
    return code


def main() -> None:
    nb = json.loads(SRC.read_text())
    cells = [c for c in nb["cells"] if c["cell_type"] == "code" and "class QwenAgent" in "".join(c["source"])]
    if len(cells) != 1:
        sys.exit(f"expected one agent cell, found {len(cells)}")
    cells[0]["source"] = patch_agent("".join(cells[0]["source"])).splitlines(keepends=True)
    nb["cells"].insert(0, {"cell_type": "markdown", "metadata": {}, "source": [
        "# Looks + our fixes v1 (private copy)\n", "\n",
        "goodpjw2008's GGA notebook version 27 (B2 + B19 looks, Apache 2.0), plus two changes by us: the coach is asked "
        "again soon after a scene change instead of waiting up to 15 s (GGA_REPLAN), and OBJECTS names may end in "
        "digits (GGA_OBJFIX). Set either to 0 for the original behaviour."]})
    OUT.write_text(json.dumps(nb, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
