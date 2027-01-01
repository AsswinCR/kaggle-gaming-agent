"""Mac test of a model-free playbook on a real game, with the REAL agent code (no GPU, no model).

    .venv/bin/python tools/bench/mac_playbook.py GAME PLAYBOOK [minutes] [rounds]
    e.g. .venv/bin/python tools/bench/mac_playbook.py zero_volt_x shooter 3

A playbook is a Python module in tools/playbooks/ with make(brief) -> control(s), a function called every 0.2 s
with the agent's controller state s (s.find, s.moving, s.me, s.pixel, s.mem, s.t, ...) that returns one command line.
Here it runs inside the real agent cell of looks_ours5_notebook.ipynb (AP_NOTEBOOK to change): the scripted coach
(tools/bench/mac_check_ours4.py) sends a controller in its first in-game reply and 'CODE: keep' after that, and the
agent's own compiler is swapped so that controller is the playbook. Menus and game-over screens: the controller stops
on a frozen screen, the scripted actor clicks the game's start command, and the next 'keep' resumes the playbook.

PLAYBOOK 'none' = the scripted actor alone (start + hold fire), as a floor. Each game gets its own copy of the asset
folder (runs/practice_twin_GAME), so several games can run at once in separate processes. Results are appended to
runs/playbooks/results.jsonl (not in git).
"""
import importlib
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "tools")]
os.environ.setdefault("GGA_AUTOPILOT", "0")
os.environ.setdefault("AP_NOTEBOOK", "kaggle/looks_ours5_notebook.ipynb")
import mac_check_ours4 as rig  # noqa: E402  (installs the local score readers, sets GGA_HEADLESS)
import bench_core  # noqa: E402
import practice_setup  # noqa: E402

# game -> (start command, the scripted actor's line while no controller plays)
START = {
    "radius_raid": ("click 500 475", "hold Mouse 500 300"),
    "zero_volt_x": ("click 500 500; tap Space", "hold z"),
    "space_huggers": ("hold z", "hold z"),
    "asteroid_capitalist": ("click 500 625", "hold Mouse 700 500"),
    "g2048": ("click 500 500", "tap ArrowDown"),
    "progress_knight": ("click 500 500", "click 500 500"),
    "off_line": ("tap Space", "hold ArrowLeft"),
    "canvas_cruiser": ("tap Enter", "wait 100"),
}


def brief(game):
    """What the agent is told about the game (description + controls), as for a hidden game."""
    for f in (ROOT / "data/practice_pack/games.json", ROOT / "data/games.json"):
        rows = json.loads(f.read_text())["games"]
        if game in rows:
            return {"description": rows[game].get("description", ""), "controls": rows[game].get("controls", "")}
    return {"description": "", "controls": ""}


def main():
    game, pb = sys.argv[1], sys.argv[2]
    minutes = float(sys.argv[3]) if len(sys.argv) > 3 else 2.0
    rounds = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    start, idle = START[game]
    rig.GAMES[game] = (start, idle, "")
    config = "none" if pb == "none" else "churn"          # 'churn' = the scripted coach sends a controller
    practice_setup.setup(rig.DATA, rig.DATA / "practice_pack",
                         games=[game] if game in practice_setup.WORKING else [],
                         twin=ROOT / f"runs/practice_twin_{game}_{pb}")
    ns = rig.load_agent()
    fn = None
    if pb != "none":
        sys.path.insert(0, str(ROOT / "tools/playbooks"))
        fn = importlib.import_module(pb).make(brief(game))
        ns["ctl_compile"] = lambda src: (fn, "")            # every controller the coach sends is the playbook
        sent = {"n": 0}
        orig = rig.coach_reply

        def reply():                                         # first in-game reply: a controller; then keep it
            out = orig()
            if "CODE:\ndef control" in out:
                sent["n"] += 1
                if sent["n"] > 1:
                    out = out[:out.index("CODE:\ndef control")] + "CODE: keep"
            return out
        rig.coach_reply = reply
    out_dir = ROOT / "runs/playbooks"
    rows = []
    for _ in range(rounds):
        rig.CURRENT.update(game=game, config=config, coach_calls=0, actor_calls=0)
        before = dict(ns["OURS_STATS"])
        t0 = time.time()
        row = bench_core.run_bench(make_agent=ns["QwenAgent"], apply_config=lambda c: None, games=[game],
                                   configs=[pb], minutes=minutes, rounds=1, harness=rig.DATA, out_dir=out_dir,
                                   video=os.environ.get("AP_VIDEO") == "1")[0]
        stats = {k: v - before.get(k, 0) for k, v in ns["OURS_STATS"].items()
                 if isinstance(v, (int, float)) and v != before.get(k, 0)}
        row.update(playbook=pb, minutes=minutes, wall_s=round(time.time() - t0), stats=stats)
        rows.append(row)
        print(f"RESULT {game} {pb} {minutes}min score {row['score']:.3f} raw {row['raw']} stats {stats}", flush=True)
    with open(out_dir / "results.jsonl", "a") as f:
        for row in rows:
            f.write(json.dumps(row, default=str) + "\n")


if __name__ == "__main__":
    main()
