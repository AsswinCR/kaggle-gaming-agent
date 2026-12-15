"""Our first agent: no intelligence, just enough to see the harness working.

What it does
------------
1. Opens the game the way most start screens accept: Space, Enter, centre click.
2. After that, picks a random arrow key every turn and holds it for 300 ms.
3. Writes a trace of every turn (what it saw, what it did, how late its reply
   landed) so we can study the run afterwards.

Why a trace? The game does not wait for us. The only way to know whether a
reply arrived on time, or what the screen looked like when we decided, is to
record it. Set GGA_TRACE_DIR to choose where the trace goes.
"""
from __future__ import annotations

import json
import os
import random
import time
from pathlib import Path

from gga.protocol import Action, Observation, ToolSpec

OPENING = ("Space", "Enter", "click")
ARROWS = ("ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown")
SAVE_FRAME_EVERY_S = 5.0          # game seconds between saved screenshots


class Agent:
    def __init__(self) -> None:
        self.rng = random.Random(int(os.environ.get("GGA_SEED", "0")))   # same seed: same choices
        self.last_elapsed = float("inf")
        self.turn = 0
        self.game_index = 0
        self.next_frame_save = 0.0
        self.trace_dir = Path(os.environ.get("GGA_TRACE_DIR", "trace"))
        self.trace_dir.mkdir(parents=True, exist_ok=True)
        self.trace = (self.trace_dir / "trace.jsonl").open("a")

    def step(self, obs: Observation, tools: list[ToolSpec]) -> Action:
        started = time.perf_counter()

        # One Agent plays game after game. The clock going backwards means a new game.
        if obs.elapsed_s < self.last_elapsed:
            self.turn = 0
            self.game_index += 1
            self.next_frame_save = 0.0
            self._log({"event": "new_game", "info": obs.info})
        self.last_elapsed = obs.elapsed_s
        self.turn += 1

        if obs.elapsed_s >= self.next_frame_save:          # keep a few screenshots
            name = f"game{self.game_index}_t{obs.elapsed_s:06.1f}.jpg"
            (self.trace_dir / name).write_bytes(obs.image)
            self.next_frame_save = obs.elapsed_s + SAVE_FRAME_EVERY_S

        action = self._decide(obs, tools)

        self._log({
            "turn": self.turn,
            "elapsed_s": round(obs.elapsed_s, 2),
            "frame": obs.frame,
            "n_frames": len(obs.frames),
            "n_history": len(obs.history),
            "image_bytes": len(obs.image),
            "held": obs.held,
            "last_action": obs.last_action,
            "action": {"tool": action.tool, "params": action.params},
            "think_ms": round((time.perf_counter() - started) * 1000, 2),
        })
        return action

    def _decide(self, obs: Observation, tools: list[ToolSpec]) -> Action:
        if self.turn <= len(OPENING):
            opener = OPENING[self.turn - 1]
            if opener == "click":
                return Action("click", {"x": obs.info["width"] // 2, "y": obs.info["height"] // 2})
            return Action("press_key", {"key": opener})
        return Action("press_key", {"key": self.rng.choice(ARROWS), "hold_ms": 300})

    def _log(self, record: dict) -> None:
        self.trace.write(json.dumps(record, default=str) + "\n")
        self.trace.flush()
