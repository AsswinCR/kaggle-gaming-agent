"""ours8 = ours7 + ready-made simple programs ("recipes") in the coach's prompt.

    .venv/bin/python tools/patch_looks_ours8.py     kaggle/looks_v27_notebook.ipynb -> kaggle/looks_ours8_notebook.ipynb

Applies everything in tools/patch_looks_ours7.py, then:

9. OURS_RECIPES (GGA_RECIPES, default on). Two of our tests point the same way: simple fixed programs beat clever ones.
   - 2048 (journal 66): the coach's fixed corner cycle (Down, Left, ..., Up, never Right) scored 0.682; a "smart"
     program that guessed from the screen scored 0.248, same code, same game.
   - Asteroid Capitalist (journal 61): "hold fire, aim one way" scored 0.200; our dodge-and-aim autopilot scored 0.172,
     even when it knew the ship's true position.
   The coach's prompt already names tactics by kind of game in words, but the coach still writes clever programs. So
   the controller section (CTL_COACH, in all four coach prompts) now says to start with the plainest program that
   keeps playing, and gives two copyable programs: the 2048 cycle and hold-fire-and-drift for shooters.

If ours7 shows that the example fix (GGA_EXFIX) hurt, set its default to '0' here before submitting.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patch_looks_ours7 as ours7  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "kaggle/looks_v27_notebook.ipynb"
OUT = ROOT / "kaggle/looks_ours8_notebook.ipynb"
replace_once = ours7.replace_once

PRINT_ANCHOR = "print('ours7: ours6 with the 30 s hold off by default (ours6 scored 0.351)')   # ADDED BY US (ours7)\n"
FLAG = """OURS_RECIPES = os.environ.get('GGA_RECIPES', '1') == '1'   # ADDED BY US (ours8): simple ready-made programs
print('ours8: recipes in the coach prompt', OURS_RECIPES)
"""

# The text goes just before "CODE: keep keeps the running controller", near the end of CTL_COACH.
RECIPES = (
    "Simple programs usually beat clever ones: a fixed pattern that keeps playing scores more than a program that "
    "guesses from the screen. Start with the plainest program that keeps playing; add one rule only when the score "
    "shows it is stuck. Ready-made starts:\n"
    "2048-like merge puzzles (corner strategy, never Right):\n"
    "CODE:\n"
    "def control(s):\n"
    "    k = ('ArrowDown', 'ArrowLeft', 'ArrowDown', 'ArrowLeft', 'ArrowDown', 'ArrowLeft', 'ArrowDown', 'ArrowUp')\n"
    "    s.mem['i'] = s.mem.get('i', -1) + 1\n"
    "    return 'tap ' + k[s.mem['i'] % len(k)]\n"
    "Shooters with enemies coming from one side: hold fire all the time, aimed that way, and drift slowly along the "
    "other axis (use the game's own fire and move keys; ArrowLeft / ArrowRight when enemies come from the top):\n"
    "CODE:\n"
    "def control(s):\n"
    "    d = 'ArrowUp' if s.t % 4 < 2 else 'ArrowDown'\n"
    "    return f'hold Space+{d}'\n"
)
PLAN_ANCHOR = "SYSTEM_PLAN = f'''You are an expert"
RECIPE_FIX = f"""if OURS_RECIPES:   # ADDED BY US (ours8): simple ready-made programs, before the CODE: keep line
    _k = '\\nCODE: keep keeps the running controller' if not OURS_KEEPMIN else '\\nA running controller plays at least'
    assert CTL_COACH.count(_k) == 1, 'ours8 CTL_COACH anchor'
    CTL_COACH = CTL_COACH.replace(_k, '\\n' + {RECIPES!r}.rstrip('\\n') + _k)
"""


def patch_agent(code: str) -> str:
    code = ours7.patch_agent(code)
    code = replace_once(code, PRINT_ANCHOR, PRINT_ANCHOR + FLAG)
    code = replace_once(code, PLAN_ANCHOR, RECIPE_FIX + PLAN_ANCHOR)
    return code


def main() -> None:
    nb = json.loads(SRC.read_text())
    cells = [c for c in nb["cells"] if c["cell_type"] == "code" and "class QwenAgent" in "".join(c["source"])]
    if len(cells) != 1:
        sys.exit(f"expected one agent cell, found {len(cells)}")
    cells[0]["source"] = patch_agent("".join(cells[0]["source"])).splitlines(keepends=True)
    nb["cells"].insert(0, {"cell_type": "markdown", "metadata": {}, "source": [
        "# Looks + our fixes v8 (private copy)\n", "\n",
        "goodpjw2008's GGA notebook version 27 (B2 + B19 looks, Apache 2.0), plus changes by us: the coach is asked "
        "again soon after a scene change (GGA_REPLAN), OBJECTS names may end in digits (GGA_OBJFIX), the looks "
        "tracker finds an object again by shape when its colour changes and retries a rough box (GGA_LOOKFIX), a "
        "controller the coach writes without the CODE: label is still run (GGA_CODEFIX), the coach's example "
        "controllers show the CODE: label (GGA_EXFIX), and the coach's prompt has two simple ready-made programs, "
        "for 2048-like puzzles and shooters (GGA_RECIPES). A 30 s minimum for a running controller (GGA_KEEPMIN=1) "
        "and a shooter autopilot (GGA_AUTOPILOT=1) are in the code but off. Set any flag to 0 for the original "
        "behaviour."]})
    OUT.write_text(json.dumps(nb, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
