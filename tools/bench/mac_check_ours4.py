"""Mac test of the ours4 shooter autopilot with the REAL agent code and a scripted stand-in for the model.

    .venv/bin/python tools/patch_looks_ours4.py                    (builds kaggle/looks_ours4_notebook.ipynb)
    .venv/bin/python tools/bench/mac_check_ours4.py [minutes] [rounds] [games,...] [configs,...]

No GPU and no model: the agent cell of looks_ours4_notebook.ipynb runs as is, but
  - the coach (BACKGROUND_COACH) always answers with the same scripted reply for the game: click to start, and in
    config 'ap' also the SHOOTER line that switches the autopilot on;
  - the actor (MANAGER.generate) answers with a "hold fire" line for the game, and every 8th call with the start
    command (as the real actor clicks a menu's button when the coach's notes say so).
So 'fire' = start the game and hold fire, never dodge (a model-free baseline), and 'ap' = the same plus the autopilot.
Config 'nolabel' (with AP_NOTEBOOK=kaggle/looks_ours5_notebook.ipynb): the coach writes a controller in a ```python
block without the CODE: label; ours5 must run it (stats code_nolabel, ctl_code), ours4 must not.
Config 'churn' (with AP_NOTEBOOK=kaggle/looks_ours6_notebook.ipynb): the coach sends a different controller in every
reply; ours6 must hold most of them (code_held) and start a new one only every 30 s or more, ours5 starts each one.
Config 'recipe' (with AP_NOTEBOOK=kaggle/looks_ours8_notebook.ipynb, game g2048): the coach sends the 2048 program
from ours8's prompt once, then CODE: keep; compare with 'fire' (the actor alone).
Needs the practice pack in data/practice_pack (journal entry 59). Writes to runs/bench_mac_ours4 (not in git).
"""
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
sys.path[:0] = [str(DATA), str(ROOT / "tools"), str(Path(__file__).parent)]
os.environ.setdefault("GGA_HEADLESS", "1")
os.environ.setdefault("GGA_AUTOPILOT", "1")   # the autopilot is off by default in the notebook

import local_readers  # noqa: E402
local_readers.install()
import bench_core  # noqa: E402
import practice_setup  # noqa: E402

# game -> (start command the coach sends, the actor's fire line, the SHOOTER line)
GAMES = {
    "radius_raid": ("click 500 475", "hold Mouse 500 300", "SHOOTER: move=wasd fire=mouse aim=mouse"),
    "zero_volt_x": ("click 500 500; tap Space", "hold z", "SHOOTER: move=arrows fire=z aim=up"),
    "space_huggers": ("hold z", "hold z", "SHOOTER: move=arrows fire=z aim=facing"),
    "asteroid_capitalist": ("click 500 625", "hold Mouse 700 500", "SHOOTER: move=wasd fire=mouse aim=mouse"),
    "g2048": ("tap ArrowDown", "tap ArrowLeft", ""),
}
CURRENT = {"game": None, "config": None, "coach_calls": 0, "actor_calls": 0}


def coach_reply():
    start, fire, shooter = GAMES[CURRENT["game"]]
    menu = CURRENT["coach_calls"] <= 2                     # the first replies: the title / start screen
    lines = ["SCREEN: title menu, click to start" if menu else "SCREEN: (scripted) in game", "SCORE: ?", "LEARNED: (scripted test)", "PLAN: start, then shoot", "MODE: live",
             f"ACT: {start}", "OBJECTS: none", "CODE: none"]
    if CURRENT["config"] == "ap" and not menu:
        lines.append(shooter)
    if CURRENT["config"] == "nolabel" and not menu:      # ours5 check: a controller with no CODE: label
        lines.remove("CODE: none")
        lines += ["```python", "def control(s):", f"    return '{fire}'", "```"]
    if CURRENT["config"] == "churn" and not menu:        # ours6 check: a different controller in every reply
        lines.remove("CODE: none")
        lines += ["CODE:", "def control(s):", f"    s.mem['v'] = {CURRENT['coach_calls']}", f"    return '{fire}'"]
    if CURRENT["config"] == "recipe" and not menu:       # ours8 check: the coach copies the prompt's 2048 recipe
        lines.remove("CODE: none")
        if CURRENT.get("recipe_sent"):
            lines.append("CODE: keep")
        else:
            lines += ["CODE:", RECIPE_2048]
            CURRENT["recipe_sent"] = True
    return "\n".join(lines)


RECIPE_2048 = ""   # set in main() from the notebook's own CTL_COACH (config 'recipe')


class FakeCoach:
    def generate(self, system, images, text, prefill, max_new, mode, budget=None, convo=None):
        CURRENT["coach_calls"] += 1
        time.sleep(1.0)                                    # a coach reply takes a while
        out = coach_reply()
        if convo is not None:
            convo.add(text, out, "", 0)
        return out


class FakeManager:
    timing = dict(ACT_SECONDS=0.25, PLAN_SECONDS=2.5, PLAN_EVERY_S=15.0, PLAN_MIN_GAP_S=6.0,
                  ACT_MAX_TOKENS=56, PLAN_MAX_TOKENS=1000)

    def ready(self):
        return True

    def generate(self, system, images, text, prefill, max_new, mode, *a, **k):
        CURRENT["actor_calls"] += 1
        start, fire, _ = GAMES[CURRENT["game"]]
        return start if CURRENT["actor_calls"] % 8 == 1 else fire   # now and then the start / menu click


def load_agent():
    """Run the notebook's backend + agent cells in one namespace, with the model swapped for the fakes."""
    nb = json.loads((ROOT / os.environ.get("AP_NOTEBOOK", "kaggle/looks_ours4_notebook.ipynb")).read_text())
    cells = ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]
    backend = next(c for c in cells if "class FlashNextBackend" in c)
    agent = next(c for c in cells if "class QwenAgent" in c)
    ns = {"__name__": "ours4_agent", "MANAGER": FakeManager(), "FLASH_URL": "http://127.0.0.1:1",
          "SERVED_MODEL_NAME": "fake", "NOTEBOOK_START_TIME": time.time(), "FLASH_PROC": None, "FLASH_ARGS": None}
    exec(compile(backend, "<backend cell>", "exec"), ns)
    ns["MANAGER"] = FakeManager()
    exec(compile(agent, "<agent cell>", "exec"), ns)
    ns["BACKGROUND_COACH"].client = FakeCoach()
    return ns


def add_oracle(ns):
    """GGA_AP_ORACLE=1, Asteroid only: tell the autopilot where the ship really is, found by the Asteroid scripted
    solver's own pixel reader (the only bright green object below the HUD). Tests dodging and aiming on their own."""
    nb = json.loads((ROOT / "kaggle/looks_ours4_notebook.ipynb").read_text())
    src = next("".join(c["source"]) for c in nb["cells"]
               if "".join(c["source"]).startswith("%%writefile /kaggle/working/solvers/asteroid_capitalist.py"))
    sol = {"__name__": "ac_solver"}
    exec(compile(src.split("\n", 1)[1], "<asteroid solver>", "exec"), sol)
    seen = {}
    step = ns["QwenAgent"].step

    def spy(self, obs, tools):
        seen["image"], seen["agent"] = obs.image, self
        return step(self, obs, tools)

    def oracle():
        if CURRENT["game"] != "asteroid_capitalist" or "image" not in seen:
            return None
        ships = sol["_perceive"](seen["image"])[2]
        if not ships:
            return None
        x, y, n, w, h = max(ships, key=lambda b: b[2])
        a = seen["agent"]
        W, H = sol["Image"].open(sol["io"].BytesIO(seen["image"])).size      # (blobs are in screen px)
        l, t, r, b = a.fbox if a.fbox else (0, 0, W, H)
        gx, gy = (x - l) * 1000.0 / (r - l), (y - t) * 1000.0 / (b - t)
        gw, gh = max(10, w * 1000.0 / (r - l)), max(10, h * 1000.0 / (b - t))
        return ns["_make_point"](gx, gy, gw, gh)

    ns["QwenAgent"].step = spy
    ns["AP_ORACLE"] = oracle


def main():
    minutes = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
    rounds = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    games = sys.argv[3].split(",") if len(sys.argv) > 3 else list(GAMES)
    configs = sys.argv[4].split(",") if len(sys.argv) > 4 else ["fire", "ap"]
    practice_setup.setup(DATA, DATA / "practice_pack", games=[g for g in games if g in practice_setup.WORKING],
                         twin=ROOT / "runs/practice_twin")
    ns = load_agent()
    global RECIPE_2048
    if "recipe" in configs:
        import re
        RECIPE_2048 = re.search(r"never Right\):\nCODE:\n(def control\(s\):\n(?:    .*\n)+)", ns["CTL_COACH"]).group(1).rstrip()
    if os.environ.get("GGA_AP_ORACLE") == "1":
        add_oracle(ns)
    out = ROOT / "runs/bench_mac_ours4"
    rows = []
    for r in range(rounds):
        for g in games:
            for c in configs:
                CURRENT.update(game=g, config=c, coach_calls=0, actor_calls=0, recipe_sent=False)
                before = dict(ns["OURS_STATS"])
                row = bench_core.run_bench(make_agent=ns["QwenAgent"], apply_config=lambda c: None, games=[g],
                                           configs=[c], minutes=minutes, rounds=1, harness=DATA, out_dir=out,
                                           video=os.environ.get("AP_VIDEO") == "1")[0]
                stats = {k: v - before.get(k, 0) for k, v in ns["OURS_STATS"].items()
                         if isinstance(v, (int, float)) and v != before.get(k, 0)}
                row.update(coach_calls=CURRENT["coach_calls"], actor_calls=CURRENT["actor_calls"], stats=stats)
                rows.append(row)
                print(f"  {g:20s} {c:5s} score {row['score']:.3f} raw {row['raw']} coach {CURRENT['coach_calls']} "
                      f"actor {CURRENT['actor_calls']} stats {stats}", flush=True)
    with open(out / "mac_ours4_rows.jsonl", "a") as f:
        for row in rows:
            f.write(json.dumps(row, default=str) + "\n")
    print("\nmean per game and config:")
    for g in games:
        print(f"  {g:20s} " + "  ".join(
            f"{c} {sum(x['score'] for x in rows if x['game'] == g and x['config'] == c) / rounds:.3f}"
            for c in configs))


if __name__ == "__main__":
    main()
