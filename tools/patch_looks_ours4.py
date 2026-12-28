"""ours4 = ours2 + a built-in shooter autopilot (docs/research/shooter_autopilot.md, docs/JOURNAL.md entries 57-60).

    .venv/bin/python tools/patch_looks_ours4.py     kaggle/looks_v27_notebook.ipynb -> kaggle/looks_ours4_notebook.ipynb

Applies everything in tools/patch_looks_ours2.py (and so ours1), then:

5. OURS_AUTOPILOT (GGA_AUTOPILOT, default OFF since journal 61: it lost to "hold fire" on the Mac). The practice test (entry 57) scored about 0 on shooters even though
   the coach may write its own controller there. Now the coach can instead write one line,
       SHOOTER: move=arrows|wasd|mouse fire=space|z|x|mouse|auto aim=mouse|up|down|left|right|facing|none
   and our fixed controller (tools/autopilot_cell.py) plays every grid point: it finds the player (s.me(), else the
   object the coach named 'player'), dodges what moves toward it, keeps firing and aims at / lines up with the
   nearest enemy. It runs as an ordinary Controller, so the existing hand-backs (menu, frozen screen, scene change,
   not renewed for 75 s) and resumes all apply. With no SHOOTER line nothing changes. A controller the coach writes
   itself (CODE with def control) wins over the SHOOTER line.
   Also counts, in OURS_STATS: coach controllers started (ctl_code), controller stops by reason (stop_* for the
   coach's, ap_stop_* for the autopilot's), autopilot starts / calls / calls with the player found / probes.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patch_looks_ours2 as ours2  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "kaggle/looks_v27_notebook.ipynb"
OUT = ROOT / "kaggle/looks_ours4_notebook.ipynb"
replace_once = ours2.replace_once
AUTOPILOT = (Path(__file__).resolve().parent / "autopilot_cell.py").read_text()

PROMPTS = '''
# ---- ADDED BY US (ours4): the SHOOTER line in the coach's prompts -------------------------------------------------
def _ap_prompt(p):
    a, b = '\\nReply in exactly this format', '\\nCODE: none, keep, or a controller'
    assert p.count(a) == 1 and p.count(b) == 1, 'ours4 prompt anchors'
    p = p.replace(a, AUTOPILOT_DOC + a)
    j = p.find('\\n', p.index(b) + 1)
    j = len(p) if j < 0 else j
    return p[:j] + '\\nSHOOTER: none, or move=... fire=... aim=... to let the built-in autopilot play (shooters only)' + p[j:]


if OURS_AUTOPILOT:
    SYSTEM_PLAN, SYSTEM_PLAN_REFLECT, SYSTEM_PLAN_LOOKS, SYSTEM_PLAN_REFLECT_LOOKS = map(
        _ap_prompt, (SYSTEM_PLAN, SYSTEM_PLAN_REFLECT, SYSTEM_PLAN_LOOKS, SYSTEM_PLAN_REFLECT_LOOKS))
'''

ADVICE_OLD = """            self._ctl_advice(out)
            self._turn_advice(fields)
"""
ADVICE_NEW = """            self._ctl_advice(out)
            self._shooter_advice(out)   # ADDED BY US (ours4)
            self._turn_advice(fields)
"""

METHOD_ANCHOR = "    def _ctl_brief(self, el):\n"
METHOD = '''    def _shooter_advice(self, out):
        """ADDED BY US (ours4): the coach's SHOOTER line starts, renews or stops the built-in autopilot."""
        if not OURS_AUTOPILOT:
            return
        cfg = ap_config(out)
        if cfg is None:
            return
        el = self.last_elapsed
        c = self.ctl
        mine = c is not None and isinstance(c.fn, Autopilot)
        if cfg == 'off':
            if mine:
                self._ctl_stop('the coach said SHOOTER: none', el)
                self.ctl = None
            return
        if coach_reads_menu(out):
            OURS_STATS['ap_menu_skip'] = OURS_STATS.get('ap_menu_skip', 0) + 1
            return                                     # a menu / game-over screen: the actor plays it
        if re.search(r'def\\s+control', out) and c is not None and not mine:
            return                                     # the coach's own controller wins
        if mine and c.fn.cfg == cfg:
            if not c.on:
                self.ctl_events.append(f'autopilot resume {el:.1f}s')
                c.still = 0
            c.on, c.renewed, c.errors = True, el, 0
            return
        ap = getattr(self, 'ap', None)
        if ap is None or ap.cfg != cfg or getattr(self, 'ap_game', None) != self.game_epoch:
            ap = self.ap = Autopilot(cfg)
            self.ap_game = self.game_epoch
        self.ctl = Controller(ap, '[autopilot] ' + ap_line(cfg), el)
        self.ctl_note = ''
        self.ctl_cur = self.ctl_prev = None
        self.ctl_events.append(f'autopilot start {el:.1f}s: {ap_line(cfg)}')
        OURS_STATS['ap_start'] += 1

'''

NONE_OLD = """            elif head.startswith(('none', 'no', 'stop', 'n/a', '-')) and self.ctl is not None:"""
NONE_NEW = """            elif (head.startswith(('none', 'no', 'stop', 'n/a', '-')) and self.ctl is not None
                  and not isinstance(self.ctl.fn, Autopilot)):   # ADDED BY US (ours4): CODE: none leaves the autopilot"""

CODE_OLD = """        self.ctl = Controller(fn, code, el)
        self.ctl_note = ''
"""
CODE_NEW = """        self.ctl = Controller(fn, code, el)
        OURS_STATS['ctl_code'] = OURS_STATS.get('ctl_code', 0) + 1   # ADDED BY US (ours4)
        self.ctl_note = ''
"""

STOP_OLD = """        if c.on:
            self.ctl_events.append(f'stop {el:.1f}s after {c.n} calls: {why}')
"""
STOP_NEW = """        if c.on:
            self.ctl_events.append(f'stop {el:.1f}s after {c.n} calls: {why}')
            _k = ('ap_stop_' if isinstance(c.fn, Autopilot) else 'stop_') + (re.sub(r'[^a-z]+', '_', why.lower()).strip('_')[:18] or 'x')
            OURS_STATS[_k] = OURS_STATS.get(_k, 0) + 1   # ADDED BY US (ours4)
"""

CELL_ANCHOR = "CTL_PLAN_EVERY_S = 6.0   # coach period while a controller plays\n"
PROMPT_ANCHOR = ("SYSTEM_PLAN_LOOKS, SYSTEM_PLAN_REFLECT_LOOKS = looks_prompt(SYSTEM_PLAN), "
                 "looks_prompt(SYSTEM_PLAN_REFLECT)\n")


def patch_agent(code: str) -> str:
    code = ours2.patch_agent(code)
    code = replace_once(code, CELL_ANCHOR, AUTOPILOT + "\n\n" + CELL_ANCHOR)
    code = replace_once(code, PROMPT_ANCHOR, PROMPT_ANCHOR + PROMPTS)
    code = replace_once(code, ADVICE_OLD, ADVICE_NEW)
    code = replace_once(code, METHOD_ANCHOR, METHOD + METHOD_ANCHOR)
    code = replace_once(code, CODE_OLD, CODE_NEW)
    code = replace_once(code, NONE_OLD, NONE_NEW)
    code = replace_once(code, STOP_OLD, STOP_NEW)
    return code


def main() -> None:
    nb = json.loads(SRC.read_text())
    cells = [c for c in nb["cells"] if c["cell_type"] == "code" and "class QwenAgent" in "".join(c["source"])]
    if len(cells) != 1:
        sys.exit(f"expected one agent cell, found {len(cells)}")
    cells[0]["source"] = patch_agent("".join(cells[0]["source"])).splitlines(keepends=True)
    nb["cells"].insert(0, {"cell_type": "markdown", "metadata": {}, "source": [
        "# Looks + our fixes v4 (private copy)\n", "\n",
        "goodpjw2008's GGA notebook version 27 (B2 + B19 looks, Apache 2.0), plus changes by us: the coach is asked "
        "again soon after a scene change (GGA_REPLAN), OBJECTS names may end in digits (GGA_OBJFIX), the looks "
        "tracker finds an object again by shape when its colour changes and retries a rough box (GGA_LOOKFIX), and "
        "a built-in shooter autopilot the coach switches on with one SHOOTER line (GGA_AUTOPILOT). "
        "Set any of them to 0 for the original behaviour."]})
    OUT.write_text(json.dumps(nb, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
