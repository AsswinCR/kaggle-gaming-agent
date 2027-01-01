"""Check pick_playbook (ours10 patch) on every game brief we have, plus made-up briefs in the style of hidden games.

    .venv/bin/python tools/playbooks/tests/check_pick.py
"""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
import patch_looks_ours9 as p9  # noqa: E402
import patch_looks_ours10 as p10  # noqa: E402

code = p9.cell_code()
assert code.count(p10.PICK_OLD) == 1, "ours9 picker text not found"
code = code.replace(p10.PICK_OLD, p10.PICK_NEW)
ns = {"os": os, "re": re}
exec(code.replace("print('ours9", "(lambda *a: None)('ours9"), ns)
pick = ns["pick_playbook"]

KNOWN_SHOOTERS = {"zero_volt_x", "radius_raid", "asteroid_capitalist"}
bad = 0
for f in ("data/games.json", "data/practice_pack/games.json"):
    for gid, g in json.loads((ROOT / f).read_text())["games"].items():
        got = pick(g.get("description", ""), g.get("controls", ""))
        want = "shooter" if gid in KNOWN_SHOOTERS else None
        bad += got != want
        print(f"{'OK ' if got == want else 'BAD'} {gid:22} {got}")

# made-up briefs: (description, controls, expected)
MADE_UP = [
    ("Survive endless waves of zombies in a top-down arena. Score is zombies killed.",
     "WASD to move, aim with the mouse, left click to fire.", "shooter"),
    ("Defend the planet from descending invaders. Score is the in-game score.",
     "Left/Right arrows move the cannon; Space shoots.", "shooter"),
    ("Pilot a ship through an asteroid field and blast the rocks apart.",
     "Arrow keys rotate and thrust, Space fires.", "shooter"),
    ("Bullet hell: dodge patterns of bullets and take down the boss.",
     "Arrow keys move, Z shoots, Shift slows down.", "shooter"),
    ("Twin-stick arena survival against robots.", "WASD moves, the mouse aims, hold the mouse button to fire.", "shooter"),
    ("Run and gun through an alien base, killing aliens.", "Arrow keys move and jump, X shoots.", None),
    ("Jump between platforms and collect coins.", "Arrows move, Space jumps.", None),
    ("Steer your car around the track and finish laps.", "Arrow keys steer, Space fires a missile.", None),
    ("Match three gems to clear the board.", "Click and drag gems.", None),
    ("A dungeon crawler: defeat monsters and find the stairs.", "Arrow keys move; attack by walking into monsters.", None),
    ("Dodge the falling blocks for as long as you can.", "Left and right arrows move.", None),
]
for d, c, want in MADE_UP:
    got = pick(d, c)
    bad += got != want
    print(f"{'OK ' if got == want else 'BAD'} made-up: {d[:60]:60} {got}")
print("ALL OK" if bad == 0 else f"{bad} WRONG")
