"""ours10 = ours9 + a wider shooter pick (no change to any prompt, nor to how the three known shooters play).

    .venv/bin/python tools/patch_looks_ours10.py     kaggle/looks_v27_notebook.ipynb -> kaggle/looks_ours10_notebook.ipynb

Applies everything in tools/patch_looks_ours9.py (0.387), then:

11. pick_playbook() also recognises shooters described as waves of zombies/aliens/robots, invaders, asteroids,
    bullet hell, twin-stick, lasers, dogfights, "gun down", "kill/defeat enemies" (still only when the controls mention
    fire, shoot, a gun, a laser or a blaster), and never picks the shooter when the controls have a jump key (a
    platformer: the shooter scored 0.006 on Space Huggers, journal 72).
    The shooter playbook itself (tools/playbooks/shooter.py, embedded from disk) now reads "descending", "invaders",
    "falling" and "bullet hell" as a vertical game, and when the brief does not say where enemies come from it
    drifts on both axes instead of only up and down. On the 18 game briefs we have it picks exactly as ours9
    (tools/playbooks/tests/check_pick.py), and the three known shooters get the same keys and drift as before.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patch_looks_ours4 as ours4  # noqa: E402
import patch_looks_ours9 as ours9  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "kaggle/looks_v27_notebook.ipynb"
OUT = ROOT / "kaggle/looks_ours10_notebook.ipynb"
replace_once = ours4.replace_once

PICK_OLD = r"""    if re.search(r"shoot|shooter|shoot-'?em-?up|blast|destroy(ing)? (enemy|enemies|rival|alien)", d) and \
            re.search(r'\b(fire|fires|shoot|shoots)\b', c):
        return 'shooter'
"""
PICK_NEW = r"""    if re.search(r'\bjump', c):                       # ADDED BY US (ours10): a jump key = a platformer
        return None
    if re.search(r"shoot|shooter|shoot-'?em-?up|blast|destroy(ing)? (the )?(enem|rival|alien|invader|ship|asteroid)"
                 r"|bullet.?hell|twin.?stick|gun(s|ning)? down|invaders|asteroids|lasers?\b|dogfight"
                 r"|waves? of (enem|alien|zombie|invader|ship|monster|drone|robot)"
                 r"|(kill|defeat) (the )?(enem|alien|zombie|invader|monster|drone|robot)", d) and \
            re.search(r'\b(fire|fires|firing|shoot|shoots|shooting|lasers?|blasters?|guns?)\b', c):   # (ours10: wider)
        return 'shooter'
"""
FLAG_OLD = "print('ours9: playbooks', OURS_PLAYBOOKS, sorted(PLAYBOOK_MAKERS))\n"
FLAG_NEW = FLAG_OLD + "print('ours10: wider shooter pick True')\n"


def patch_agent(code: str) -> str:
    code = ours9.patch_agent(code)
    code = replace_once(code, PICK_OLD, PICK_NEW)
    code = replace_once(code, FLAG_OLD, FLAG_NEW)
    return code


def main() -> None:
    nb = json.loads(SRC.read_text())
    cells = [c for c in nb["cells"] if c["cell_type"] == "code" and "class QwenAgent" in "".join(c["source"])]
    if len(cells) != 1:
        sys.exit(f"expected one agent cell, found {len(cells)}")
    cells[0]["source"] = patch_agent("".join(cells[0]["source"])).splitlines(keepends=True)
    nb["cells"].insert(0, {"cell_type": "markdown", "metadata": {}, "source": [
        "# Looks + our fixes v10 (private copy)\n", "\n",
        "goodpjw2008's GGA notebook version 27 (B2 + B19 looks, Apache 2.0), plus changes by us: the coach is asked "
        "again soon after a scene change (GGA_REPLAN), OBJECTS names may end in digits (GGA_OBJFIX), the looks "
        "tracker finds an object again by shape when its colour changes and retries a rough box (GGA_LOOKFIX), a "
        "controller the coach writes without the CODE: label is still run (GGA_CODEFIX), and a model-free shooter "
        "playbook, chosen from the game's description, plays shoot-'em-ups and arena shooters (GGA_PLAYBOOKS). "
        "A shooter autopilot (GGA_AUTOPILOT=1) is in the code but off. Set any flag to 0 for the original "
        "behaviour."]})
    OUT.write_text(json.dumps(nb, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
