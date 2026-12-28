"""Check tools/bench/practice_setup.py on the Mac without the real pack.

    .venv/bin/python tools/bench/mac_check_practice.py [minutes]   (writes to runs/, not in git)

It builds a stand-in pack with the same layout (gga_practice/readers.py + readers.json, games.json, assets/)
holding one "practice" game, fake_off: Off Line's own files under a new id and folder, with our Off Line
reader written as pack data. Then, like the notebook, it imports the harness first, runs setup(), and plays
fake_off and off_line with a random agent. fake_off must load from the new folder and get a score.
"""
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
sys.path[:0] = [str(DATA), str(ROOT / "tools"), str(Path(__file__).parent)]
os.environ.setdefault("GGA_HEADLESS", "1")

import local_readers  # noqa: E402  (imports the harness, as the notebook does before the bench)
local_readers.install()
import bench_core  # noqa: E402
import practice_setup  # noqa: E402
import random  # noqa: E402
from gga.protocol import Action  # noqa: E402


class PokeAgent:
    """As in mac_check.py: a random arrow key or space, or a wait."""
    def step(self, obs, tools):
        if random.random() < 0.7:
            return Action("press_key", {"key": random.choice(["ArrowLeft", "ArrowRight", "ArrowUp", " "]),
                                        "hold_ms": 300})
        return Action("skip", {})


PACK = ROOT / "runs/fake_practice_pack"
READERS_PY = '''import json
from pathlib import Path
SPEC = Path(__file__).with_name("readers.json")
def build_readers(games=None):
    from gga.state import Hook, Reader, reader_js
    out = {}
    for game_id, row in json.loads(SPEC.read_text()).items():
        if games is not None and game_id not in games:
            continue
        hooks = tuple(Hook(h["path"], h["sha256"], replace=tuple(map(tuple, h.get("replace", ()))),
                           append=reader_js(h["body"]) if h.get("body") else "") for h in row["hooks"])
        out[game_id] = Reader(game_id, hooks, aggregation=row.get("aggregation", "max"), note=row.get("note", ""))
    return out
'''


def build_pack() -> None:
    if PACK.exists():
        shutil.rmtree(PACK)
    (PACK / "gga_practice").mkdir(parents=True)
    (PACK / "gga_practice/install.py").write_text("# stand-in\n")
    (PACK / "gga_practice/__init__.py").write_text("")
    (PACK / "gga_practice/readers.py").write_text(READERS_PY)
    (PACK / "assets/Racing2").mkdir(parents=True)
    os.symlink(DATA / "assets/Racing/off-line", PACK / "assets/Racing2/fake-off")
    h = local_readers.OFF_LINE.hooks[0]
    body = ("if (typeof gameScene === 'undefined' || !gameScene) return {state:'loading', value:0};"
            "return {state: gameScene.visible ? 'playing' : 'menu', value: Math.floor(score / 10)};")
    (PACK / "gga_practice/readers.json").write_text(json.dumps({"fake_off": {"aggregation": "max", "hooks": [
        {"path": h.path.replace("Racing/off-line", "Racing2/fake-off"), "sha256": h.sha256, "body": body}]}}))
    row = json.loads((DATA / "games.json").read_text())["games"]["off_line"]
    row = {k: v for k, v in row.items() if k not in ("published", "host_split", "leaderboard")}
    row.update(split="practice", entry=row["entry"].replace("Racing/off-line", "Racing2/fake-off"))
    (PACK / "games.json").write_text(json.dumps({"games": {"fake_off": row}}))


import gga.game, gga.runner, gga.browser  # noqa: E402,F401  (already loaded before setup, the hard case)
build_pack()
assert practice_setup.find_pack(str(ROOT / "runs")) == PACK
chosen = practice_setup.setup(DATA, PACK, games=["fake_off"], twin=ROOT / "runs/fake_practice_twin")
from gga.game import Game  # noqa: E402
g = Game("fake_off")
print("fake_off spec entry:", g.spec.entry, "published:", g.spec.published)
g.stop()
minutes = float(sys.argv[1]) if len(sys.argv) > 1 else 0.3
rows = bench_core.run_bench(make_agent=PokeAgent, apply_config=lambda c: None, games=["fake_off", "off_line"],
                            configs=["x"], minutes=minutes, rounds=1, harness=DATA,
                            out_dir=ROOT / "runs/bench_mac_check_practice", video=False)
for r in rows:
    print(r["game"], "score", r["score"], "raw", r["raw"], "reading", r.get("reading"), "steps", r["steps"],
          "driver_error", r.get("driver_error"))
assert all(r["score"] is not None for r in rows), "a game got no score"
print("practice check OK")
