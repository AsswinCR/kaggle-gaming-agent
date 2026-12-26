"""ours3 = ours2 + steering controllers that let go of the keys (docs/JOURNAL.md entry 50).

    .venv/bin/python tools/patch_looks_ours3.py     kaggle/looks_v27_notebook.ipynb -> kaggle/looks_ours3_notebook.ipynb

Applies everything in tools/patch_looks_ours2.py (and so ours1), then:

4. OURS_STEERFIX (GGA_STEERFIX, default on). The coach's controller prompt says, for paddle / catcher / steering
   games, "'hold ArrowLeft' when it is left of you, 'hold ArrowRight' when right, '' when close". But '' means
   *keep the current input*, and an open-ended hold lasts 1.6 s (TRAIL_HOLD_MS). So "close, stop steering" really
   means "keep turning for up to 1.6 s": the player overshoots the target and swings back and forth.
   - prompt: "'wait 50' when close (lets go), short taps such as 'hold ArrowLeft 80' near the target";
   - code: a controller that returns '' right after an open-ended hold of movement keys only (arrows / WASD, no
     mouse, no fire) gets its keys released once, instead of held on. Any other '' still keeps the input.
   Also counts controller calls and releases in OURS_STATS (printed with the coach stats), to see how much of each
   game the controller drives.
   ours_use_steer_prompt(on) switches the prompt at run time (the test bench uses it between games).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patch_looks_ours2 as ours2  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "kaggle/looks_v27_notebook.ipynb"
OUT = ROOT / "kaggle/looks_ours3_notebook.ipynb"
replace_once = ours2.replace_once

FLAG = """OURS_STEERFIX = os.environ.get('GGA_STEERFIX', '1') == '1'  # ADDED BY US (ours3): steering lets go of the keys
print('ours3: steer fix', OURS_STEERFIX)
"""

STEER_OLD = "'' when close."
STEER_NEW = ("'wait 50' when close (that lets go: a held key keeps turning for over a second). Near the target steer "
             "in short taps such as 'hold ArrowLeft 80'; hold longer only when far off.")

PROMPTS = f'''
# ---- ADDED BY US (kaggle_gaming_agent, ours3): steering prompt, see tools/patch_looks_ours3.py ----------------------
_OURS_PLANS_V27 = (SYSTEM_PLAN, SYSTEM_PLAN_REFLECT, SYSTEM_PLAN_LOOKS, SYSTEM_PLAN_REFLECT_LOOKS)
_OURS_PLANS_STEER = tuple(p.replace({STEER_OLD!r}, {STEER_NEW!r}) for p in _OURS_PLANS_V27)
assert all(a.count({STEER_OLD!r}) == 1 and a != b for a, b in zip(_OURS_PLANS_V27, _OURS_PLANS_STEER))


def ours_use_steer_prompt(on):
    global SYSTEM_PLAN, SYSTEM_PLAN_REFLECT, SYSTEM_PLAN_LOOKS, SYSTEM_PLAN_REFLECT_LOOKS
    SYSTEM_PLAN, SYSTEM_PLAN_REFLECT, SYSTEM_PLAN_LOOKS, SYSTEM_PLAN_REFLECT_LOOKS = (
        _OURS_PLANS_STEER if on else _OURS_PLANS_V27)


ours_use_steer_prompt(OURS_STEERFIX)
_OURS_MOVE_KEYS = {{'ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'a', 'd', 'w', 's', 'A', 'D', 'W', 'S'}}


def _ours_moving_hold(line):
    """True for one open-ended hold of movement keys only (no length, no mouse, no fire)."""
    try:
        ops = parse_program(line) if line else []
    except Exception:
        return False
    if len(ops) != 1:
        return False
    o = ops[0]
    return (o.get('op') == 'hold' and o.get('ms') is None and not o.get('buttons') and not o.get('xy')
            and bool(o.get('keys')) and all(k in _OURS_MOVE_KEYS for k in o['keys']))
# ---- end of ours3 prompt part -----------------------------------------------------------------------------------
'''

STEP_OLD = """            elif not text or (text == c.last and el - c.last_t < CTL_RESEND_S"""
STEP_NEW = """            elif OURS_STEERFIX and not text and _ours_moving_hold(c.last):   # ADDED BY US (ours3): let go
                OURS_STATS['ctl_release'] = OURS_STATS.get('ctl_release', 0) + 1
                c.last, c.last_t = 'wait 50', el
                return self._send(parse_program('wait 50'), W, H, el, skey), 0.0
            elif not text or (text == c.last and el - c.last_t < CTL_RESEND_S"""

COUNT_OLD = """            text, fail = c.call(self.ctl_cur, self.ctl_prev, el, self.ctl_track)
            self.mode = 'ctl'
"""
COUNT_NEW = """            text, fail = c.call(self.ctl_cur, self.ctl_prev, el, self.ctl_track)
            self.mode = 'ctl'
            OURS_STATS['ctl_calls'] = OURS_STATS.get('ctl_calls', 0) + 1   # ADDED BY US (ours3): controller share
"""


def patch_agent(code: str) -> str:
    code = ours2.patch_agent(code)
    code = replace_once(code, "print('ours2: looks fix', OURS_LOOKFIX)\n",
                        "print('ours2: looks fix', OURS_LOOKFIX)\n" + FLAG)
    anchor = "SYSTEM_PLAN_LOOKS, SYSTEM_PLAN_REFLECT_LOOKS = looks_prompt(SYSTEM_PLAN), looks_prompt(SYSTEM_PLAN_REFLECT)\n"
    code = replace_once(code, anchor, anchor + PROMPTS)
    code = replace_once(code, STEP_OLD, STEP_NEW)
    code = replace_once(code, COUNT_OLD, COUNT_NEW)
    return code


def main() -> None:
    nb = json.loads(SRC.read_text())
    cells = [c for c in nb["cells"] if c["cell_type"] == "code" and "class QwenAgent" in "".join(c["source"])]
    if len(cells) != 1:
        sys.exit(f"expected one agent cell, found {len(cells)}")
    cells[0]["source"] = patch_agent("".join(cells[0]["source"])).splitlines(keepends=True)
    nb["cells"].insert(0, {"cell_type": "markdown", "metadata": {}, "source": [
        "# Looks + our fixes v3 (private copy)\n", "\n",
        "goodpjw2008's GGA notebook version 27 (B2 + B19 looks, Apache 2.0), plus changes by us: the coach is asked "
        "again soon after a scene change (GGA_REPLAN), OBJECTS names may end in digits (GGA_OBJFIX), the looks "
        "tracker finds an object again by shape when its colour changes and retries a rough box (GGA_LOOKFIX), and "
        "steering controllers let go of the keys when close instead of holding them on (GGA_STEERFIX). "
        "Set any of them to 0 for the original behaviour."]})
    OUT.write_text(json.dumps(nb, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
