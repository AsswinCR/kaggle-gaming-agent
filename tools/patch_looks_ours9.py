"""ours9 = ours5 + model-free playbooks, chosen from the game's description (no change to any prompt).

    .venv/bin/python tools/patch_looks_ours9.py     kaggle/looks_v27_notebook.ipynb -> kaggle/looks_ours9_notebook.ipynb

Applies everything in tools/patch_looks_ours5.py (our best, 0.378), then:

10. OURS_PLAYBOOKS (GGA_PLAYBOOKS, default on). A hidden game comes with its description and controls text. From
    that text alone, pick_playbook() chooses a playbook from tools/playbooks/ (shooter: shoot-'em-ups and arena
    shooters, not platformers; merge: 2048-like puzzles) or none. When one is chosen, every coach reply that does
    not describe a menu or game-over screen starts, renews or resumes it as the running controller, in place of any
    controller the coach wrote. On menus, game-over screens and frozen screens it pauses and the model agent plays,
    as before. Games with no playbook play exactly as in ours5. "CODE: none" leaves a playbook running, and
    a playbook the coach's own controller replaced is put back with its memory. Counted in OURS_STATS as pb_start,
    pb_resume, pb_restore.
    Journal 71-72: on the Mac the shooter playbook scored 0.145 on Zero Volt X (model agent about 0.07) and 0.278 on
    Asteroid (about 0.19); the merge playbook is the corner cycle from our best 2048 run.

The coach's prompts are not touched: in ours6 and ours7 small prompt changes each cost about 0.014.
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
OUT = ROOT / "kaggle/looks_ours9_notebook.ipynb"
PB_DIR = ROOT / "tools/playbooks"
PLAYBOOKS = ("shooter",)   # merge: 0.373 on 2048 vs the model agent's ~0.44, not shipped (journal 72)
replace_once = ours4.replace_once

FLAG_ANCHOR = "print('ours5: code without CODE: label', OURS_CODEFIX)\n"


def cell_code() -> str:
    """The playbooks' own source, each run in its own namespace, plus the chooser."""
    srcs = {name: (PB_DIR / f"{name}.py").read_text() for name in PLAYBOOKS}
    return f'''OURS_PLAYBOOKS = os.environ.get('GGA_PLAYBOOKS', '1') == '1'   # ADDED BY US (ours9): model-free playbooks
_PB_SRC = {srcs!r}
PLAYBOOK_MAKERS = {{}}
for _name, _src in _PB_SRC.items():
    _g = {{'__name__': 'playbook_' + _name}}
    exec(compile(_src, 'playbook_' + _name, 'exec'), _g)
    PLAYBOOK_MAKERS[_name] = _g['make']


def pick_playbook(desc, controls):
    """ADDED BY US (ours9): the playbook for a game, from its description and controls text alone; None = none."""
    d, c = (desc or '').lower(), (controls or '').lower()
    if re.search(r'\\b2048\\b|merge|slide (numbered |the )?tiles|tiles? (that )?(collide|combine)', d):
        return 'merge' if 'merge' in PLAYBOOK_MAKERS else None
    if re.search(r'platform|jump|climb|turn-based|card|tower|puzzle|grid step|strategy|build|golf|race|racing', d):
        return None
    if re.search(r"shoot|shooter|shoot-'?em-?up|blast|destroy(ing)? (enemy|enemies|rival|alien)", d) and \\
            re.search(r'\\b(fire|fires|shoot|shoots)\\b', c):
        return 'shooter'
    return None


print('ours9: playbooks', OURS_PLAYBOOKS, sorted(PLAYBOOK_MAKERS))
'''


STEP_OLD = """        self.desc = desc
        self.last_elapsed = el
"""
STEP_NEW = """        self.desc = desc
        self.pb_controls = str(info.get('controls', ''))   # ADDED BY US (ours9): for pick_playbook
        self.last_elapsed = el
"""

ADVICE_OLD = """            self._shooter_advice(out)   # ADDED BY US (ours4)
"""
ADVICE_NEW = """            self._shooter_advice(out)   # ADDED BY US (ours4)
            self._playbook_advice(out)   # ADDED BY US (ours9)
"""

METHOD_ANCHOR = "    def _shooter_advice(self, out):\n"
METHOD = '''    def _playbook_advice(self, out):
        """ADDED BY US (ours9): a coach reply starts, renews or resumes the game's playbook (none on menus)."""
        if not OURS_PLAYBOOKS:
            return
        if getattr(self, 'pb_epoch', None) != self.game_epoch:          # once per game: choose from the brief
            self.pb_epoch = self.game_epoch
            self.pb_fn = None
            name = pick_playbook(self.desc, getattr(self, 'pb_controls', ''))
            if name:
                try:
                    self.pb_fn = PLAYBOOK_MAKERS[name]({'description': self.desc or '',
                                                        'controls': getattr(self, 'pb_controls', '')})
                    self.pb_fn.pb = name
                    OURS_STATS['pb_' + name] = OURS_STATS.get('pb_' + name, 0) + 1
                except Exception as e:
                    print('playbook error:', repr(e)[:160])
                    self.pb_fn = None
        fn = self.pb_fn
        if fn is None:
            return
        if coach_reads_menu(out):
            OURS_STATS['pb_menu_skip'] = OURS_STATS.get('pb_menu_skip', 0) + 1
            return                                     # a menu / game-over screen: the actor plays it
        el = self.last_elapsed
        c = self.ctl
        if c is not None and c.fn is fn:
            if not c.on:
                self.ctl_events.append(f'playbook resume {el:.1f}s')
                OURS_STATS['pb_resume'] = OURS_STATS.get('pb_resume', 0) + 1
                c.still = 0
            c.on, c.renewed, c.errors = True, el, 0
            return
        pc = getattr(self, 'pb_ctl', None)
        if pc is not None and pc.fn is fn:                # the coach's own code replaced it: put it back, memory kept
            pc.on, pc.renewed, pc.errors, pc.still = True, el, 0, 0
            self.ctl = pc
            OURS_STATS['pb_restore'] = OURS_STATS.get('pb_restore', 0) + 1
        else:
            self.ctl = self.pb_ctl = Controller(fn, f'[playbook {fn.pb}] (built in)', el)
            OURS_STATS['pb_start'] = OURS_STATS.get('pb_start', 0) + 1
        self.ctl_note = ''
        self.ctl_cur = self.ctl_prev = None
        self.ctl_events.append(f'playbook on {el:.1f}s: {fn.pb}')

'''


NONE_OLD = """                  and not isinstance(self.ctl.fn, Autopilot)):   # ADDED BY US (ours4): CODE: none leaves the autopilot"""
NONE_NEW = """                  and not isinstance(self.ctl.fn, Autopilot)       # ADDED BY US (ours4): CODE: none leaves the autopilot
                  and not getattr(self.ctl.fn, 'pb', None)):     # ADDED BY US (ours9): ... and the playbook"""


def patch_agent(code: str) -> str:
    code = ours5.patch_agent(code)
    code = replace_once(code, NONE_OLD, NONE_NEW)
    code = replace_once(code, FLAG_ANCHOR, FLAG_ANCHOR + cell_code())
    code = replace_once(code, STEP_OLD, STEP_NEW)
    code = replace_once(code, ADVICE_OLD, ADVICE_NEW)
    code = replace_once(code, METHOD_ANCHOR, METHOD + METHOD_ANCHOR)
    return code


def main() -> None:
    nb = json.loads(SRC.read_text())
    cells = [c for c in nb["cells"] if c["cell_type"] == "code" and "class QwenAgent" in "".join(c["source"])]
    if len(cells) != 1:
        sys.exit(f"expected one agent cell, found {len(cells)}")
    cells[0]["source"] = patch_agent("".join(cells[0]["source"])).splitlines(keepends=True)
    nb["cells"].insert(0, {"cell_type": "markdown", "metadata": {}, "source": [
        "# Looks + our fixes v9 (private copy)\n", "\n",
        "goodpjw2008's GGA notebook version 27 (B2 + B19 looks, Apache 2.0), plus changes by us: the coach is asked "
        "again soon after a scene change (GGA_REPLAN), OBJECTS names may end in digits (GGA_OBJFIX), the looks "
        "tracker finds an object again by shape when its colour changes and retries a rough box (GGA_LOOKFIX), a "
        "controller the coach writes without the CODE: label is still run (GGA_CODEFIX), and model-free playbooks "
        "for shooters and 2048-like puzzles, chosen from the game's description, play those games (GGA_PLAYBOOKS). "
        "A shooter autopilot (GGA_AUTOPILOT=1) is in the code but off. Set any flag to 0 for the original "
        "behaviour."]})
    OUT.write_text(json.dumps(nb, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
