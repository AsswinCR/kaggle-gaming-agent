"""Test bench core: play sample games in-process with any agent and score them with our local readers.

Used two ways:
  * on Kaggle, inside the private "GGA bench" notebook (tools/patch_bench.py writes this file into it),
    where the agent is the real Qwen stack and the model server runs on the notebook's GPU;
  * on the Mac, with a trivial agent, to check the loop itself (tools/bench/mac_check.py).

It follows gga/game.py main() (the harness's own local runner) step for step, except that the agent is an
object in this process instead of a separate worker: the notebook defines its agent in notebook cells, which
a spawned worker process could not import. One agent instance plays every game, as in the evaluation.
"""
from __future__ import annotations

import json
import os
import time
import traceback
from pathlib import Path


def play(agent, game_id: str, minutes: float, harness: str | Path, video_dir: str | None = None,
         on_step=None) -> dict:
    """Play one game with `agent` (step(obs, tools) -> Action). Returns a result dict with the score."""
    from gga import lockstep as ls
    from gga.game import Game
    from gga.protocol import Action, EpisodeEnded
    from gga.runner import _end_frame

    cwd = os.getcwd()
    os.chdir(harness)                    # the harness finds games.json and assets/ relative to its root
    t_start = time.time()
    steps = errors = 0
    action_errors = 0
    think, first_error = [], None
    game = Game(game_id, video_dir=video_dir)
    try:
        end = _end_frame(game_id, minutes)
        game.initialize({"minutes": minutes})
        tools = game.tools()
        while not game.is_terminal():
            try:
                obs = game.get_observation()
            except EpisodeEnded:
                break
            if obs.info.get("remaining_s") == 0.0:
                break
            if end is not None and obs.frame is not None and obs.frame + ls.CADENCE > end:
                continue
            t0 = time.monotonic()
            try:
                action = agent.step(obs, tools)
                if not isinstance(action, Action):
                    raise TypeError(f"agent returned {type(action).__name__}, not Action")
            except Exception:
                errors += 1
                if first_error is None:
                    first_error = traceback.format_exc()[-1500:]
                action = Action("skip", {})
            think.append(time.monotonic() - t0)
            result = game.handle_tool(action.tool, action.params, None, True)
            steps += 1
            if not result.get("ok") and result.get("error") != "episode is stopped":
                action_errors += 1
            if on_step is not None:
                on_step(steps, obs)
    finally:
        game.stop()
        os.chdir(cwd)
    reading = {k: game.reading.get(k) for k in ("state", "value", "best_value", "reason")
               if game.reading and game.reading.get(k) is not None}
    think.sort()
    return {
        "game": game_id, "minutes": minutes, "score": game.get_score(), "raw": reading.get("best_value"),
        "reading": reading, "steps": steps, "agent_errors": errors, "action_errors": action_errors,
        "think_median_s": round(think[len(think) // 2], 3) if think else None,
        "think_max_s": round(think[-1], 3) if think else None,
        "wall_s": round(time.time() - t_start, 1), "first_error": first_error,
        "driver_error": getattr(game, "driver_error", None), "video": getattr(game, "video", None),
    }


def schedule(games, configs, rounds):
    """Every game under every config, the config order flipped on alternate games and rounds, so no config
    is always played first (the machine warms up, the model's cache fills)."""
    out, k = [], 0
    for r in range(rounds):
        for g in games:
            order = list(configs) if k % 2 == 0 else list(reversed(configs))
            out += [(r, g, c) for c in order]
            k += 1
    return out


def summary(rows) -> str:
    """Mean score per config, and per game: each config's scores side by side."""
    configs = sorted({r["config"] for r in rows})
    games = sorted({r["game"] for r in rows})
    lines = []
    for c in configs:
        s = [r["score"] for r in rows if r["config"] == c and r["score"] is not None]
        lines.append(f"{c:>8}: mean {sum(s) / len(s):.3f} over {len(s)} games" if s else f"{c:>8}: no scores")
    for g in games:
        cells = []
        for c in configs:
            s = [r["score"] for r in rows if r["config"] == c and r["game"] == g]
            cells.append(f"{c} " + " ".join("-" if v is None else f"{v:.3f}" for v in s))
        lines.append(f"  {g:<20} " + " | ".join(cells))
    return "\n".join(lines)


def run_bench(make_agent, apply_config, games, configs, minutes, rounds, harness, out_dir, video=True):
    """Play the schedule, writing each result to out_dir/bench_results.jsonl as it finishes."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    log = out_dir / "bench_results.jsonl"
    agent, rows = None, []
    plan = schedule(games, configs, rounds)
    print(f"bench: {len(plan)} games x {minutes} min = about {len(plan) * minutes:.0f} min", flush=True)
    for i, (r, g, c) in enumerate(plan, 1):
        apply_config(c)
        if agent is None:
            agent = make_agent()
        vdir = str(out_dir / "video" / f"{i:02d}_{c}_{g}") if video else None
        try:
            res = play(agent, g, minutes, harness, video_dir=vdir)
        except Exception:
            res = {"game": g, "score": None, "crash": traceback.format_exc()[-1500:]}
        res.update(config=c, round=r, order=i)
        rows.append(res)
        with log.open("a") as f:
            f.write(json.dumps(res) + "\n")
        print(f"bench {i}/{len(plan)}: {c:>6} {g:<20} score {res.get('score')} raw {res.get('raw')} "
              f"steps {res.get('steps')} errors {res.get('agent_errors')} think {res.get('think_median_s')}s",
              flush=True)
        if res.get("first_error") or res.get("crash"):
            print(res.get("first_error") or res.get("crash"), flush=True)
    text = summary(rows)
    (out_dir / "bench_summary.txt").write_text(text + "\n")
    print("bench summary\n" + text, flush=True)
    return rows
