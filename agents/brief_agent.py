"""Agent 2: reads the brief, and notices when the screen has frozen.

No model. It still cannot understand what is on screen. It has two abilities the
first agent lacked:

1. It reads obs.info["controls"] and works out
     - which keys start or restart the game       ("Press Space to start", "press R to play again")
     - whether starting needs a click              ("Click Play to start")
     - which keys move                             ("use the arrow keys", "WASD")
     - whether the mouse aims and fires            ("move the mouse to aim ... hold the left button to fire")
2. It keeps tiny greyscale thumbnails of recent frames. If nothing has changed
   for 2 s, or almost nothing has changed for 8 s, the game is probably on a menu
   or game-over screen, so it runs its start routine again. The slow trigger can
   misfire in a quiet game; that is the price of catching animated game-over screens.

It cannot know WHERE a button like "Play" is, so when a click is needed it tries
a list of likely places down the centre of the screen, one per attempt.

Set GGA_SEED to change the random choices (default 0).
Set GGA_TRACE_DIR to choose where the trace (trace.jsonl + screenshots) is written.
"""
from __future__ import annotations

import io
import json
import os
import random
import re
import time
from collections import deque
from pathlib import Path

from PIL import Image

from gga.protocol import Action, Observation, ToolSpec

ARROWS = ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"]
WASD = ["a", "d", "w", "s"]
START_WORDS = re.compile(r"\b(start|begin|restart|again|retry|continue|new game)\b", re.I)
PRESS_KEY = re.compile(r"\bpress(?:ing)?\s+(?:the\s+)?'?([A-Za-z0-9]|space|enter|return|escape|tab)'?(?![A-Za-z])", re.I)
KEY_LIST = re.compile(r"\bpress\s+((?:[A-Z],\s*)+[A-Z]\s+or\s+[A-Z])\b")     # "press Q, W, E or R"
# Where a start button tends to be, as fractions of the screen (x, y): centre line first.
CLICK_SPOTS = [(0.5, 0.5), (0.5, 0.625), (0.5, 0.56), (0.5, 0.7), (0.5, 0.44), (0.5, 0.78), (0.5, 0.85), (0.5, 0.35)]

THUMB = (96, 60)                  # thumbnail size for "did the screen change?"
CELL_DIFF = 10                    # a thumbnail cell whose grey level (0..255) moved more than this has changed
STATIC_SECONDS = 2.0              # this long with no change at all -> assume a menu / game-over screen
NEAR_DIFF = 0.6                   # average change (0..255) below which the screen is "nearly still"
NEAR_SECONDS = 8.0                # nearly still for this long -> probably game over with idle animations
RECLICK_SECONDS = 6.0             # click-to-start games: try a start click this often (we cannot see the menu)
SAVE_FRAME_EVERY_S = 5.0


def parse_brief(controls: str) -> dict:
    """Turn the controls sentence(s) into a small plan. Pure text rules, no model."""
    plan = {"start_keys": [], "click_start": False, "move_keys": [], "action_keys": [], "mouse_fire": False}
    for clause in re.split(r"[.;:]", controls):
        low = clause.lower()
        is_start = bool(START_WORDS.search(clause))
        keys = [k for k in PRESS_KEY.findall(clause)]
        listed = KEY_LIST.search(clause)
        if listed:
            keys += re.findall(r"[A-Z]", listed.group(1))
        keys = [_canon(k) for k in keys]
        if "any key" in low and is_start:
            keys.append("Space")
        if is_start:
            plan["start_keys"] += keys
            # "click Play to start" / "click Play again"
            if "click" in low:
                plan["click_start"] = True
        else:
            plan["action_keys"] += keys
            if re.search(r"\bclick (play|ok|start)\b", low):
                plan["click_start"] = True
        if "arrow" in low and not re.search(r"arrow keys scroll", low):
            plan["move_keys"] += ARROWS
        if "wasd" in low:
            plan["move_keys"] += WASD
        if "mouse" in low and re.search(r"\b(aim|fire|shoot)\b", low):
            plan["mouse_fire"] = True
    for name in ("start_keys", "move_keys", "action_keys"):
        plan[name] = list(dict.fromkeys(plan[name]))          # de-duplicate, keep order
    plan["action_keys"] = [k for k in plan["action_keys"] if k not in plan["start_keys"]]
    if not plan["start_keys"] and not plan["click_start"]:
        plan["start_keys"] = ["Space", "Enter"]               # nothing said: the usual suspects
        plan["click_start"] = True
    if not plan["move_keys"]:
        plan["move_keys"] = list(ARROWS)
    return plan


def _canon(key: str) -> str:
    low = key.lower()
    return {"space": "Space", "enter": "Enter", "return": "Enter", "escape": "Escape", "tab": "Tab"}.get(low, low)


class Agent:
    def __init__(self) -> None:
        self.rng = random.Random(int(os.environ.get("GGA_SEED", "0")))
        self.last_elapsed = float("inf")
        self.game_index = 0
        self.click_spot = 0                    # which CLICK_SPOTS entry to try next (kept across restarts)
        self.trace_dir = Path(os.environ.get("GGA_TRACE_DIR", "trace"))
        self.trace_dir.mkdir(parents=True, exist_ok=True)
        self.trace = (self.trace_dir / "trace.jsonl").open("a")
        self._new_game({})

    # ---- per-game state -------------------------------------------------------------
    def _new_game(self, info: dict) -> None:
        self.turn = 0
        self.plan = parse_brief(info.get("controls", ""))
        self.queue: deque[Action] = deque()    # the start routine still to play, one action per turn
        self.thumbs: deque[tuple[float, bytes]] = deque()
        self.last_start = -1e9                 # game time the start routine last ran
        self.starts = 0
        self.next_frame_save = 0.0

    # ---- the decision ---------------------------------------------------------------
    def step(self, obs: Observation, tools: list[ToolSpec]) -> Action:
        began = time.perf_counter()
        if obs.elapsed_s < self.last_elapsed:
            self.game_index += 1
            self._new_game(obs.info)
            self._log({"event": "new_game", "info": obs.info, "plan": self.plan})
        self.last_elapsed = obs.elapsed_s
        self.turn += 1
        self._save_frame(obs)

        static, nearly = self._screen_still(obs)
        reason = None
        if not self.queue:
            if self.turn == 1:
                reason = "first turn"
            elif static and obs.elapsed_s - self.last_start >= STATIC_SECONDS:
                reason = "screen frozen"
            elif nearly and obs.elapsed_s - self.last_start >= NEAR_SECONDS:
                reason = "nearly frozen"
            elif self.plan["click_start"] and obs.elapsed_s - self.last_start >= RECLICK_SECONDS:
                reason = "periodic start click"
            if reason:
                self._queue_start(obs, clicks_only=(reason == "periodic start click"))

        if self.queue:
            action = self.queue.popleft()
        elif obs.program_left_s > 0.05:
            action = Action("skip")                     # our last move is still playing: let it finish
        else:
            action = self._play(obs)

        self._log({"turn": self.turn, "elapsed_s": round(obs.elapsed_s, 2), "frame": obs.frame,
                   "static": static, "start_reason": reason, "last_action": obs.last_action,
                   "action": {"tool": action.tool, "params": action.params},
                   "think_ms": round((time.perf_counter() - began) * 1000, 2)})
        return action

    # ---- start / restart ------------------------------------------------------------
    def _queue_start(self, obs: Observation, clicks_only: bool) -> None:
        self.last_start = obs.elapsed_s
        self.starts += 1
        if not clicks_only:
            for key in self.plan["start_keys"]:
                self.queue.append(Action("press_key", {"key": key}))
        if self.plan["click_start"]:
            fx, fy = CLICK_SPOTS[self.click_spot % len(CLICK_SPOTS)]
            self.click_spot += 1
            w, h = obs.info["width"], obs.info["height"]
            self.queue.append(Action("click", {"x": int(fx * (w - 1)), "y": int(fy * (h - 1))}))

    # ---- playing: random, but shaped by the brief -------------------------------------
    def _play(self, obs: Observation) -> Action:
        rng, plan = self.rng, self.plan
        keys = []
        roll = rng.random()
        if roll < 0.80:
            keys = [rng.choice(plan["move_keys"])]
        elif roll < 0.88 and plan["action_keys"]:
            keys = [rng.choice(plan["action_keys"])]
        hold_ms = rng.choice([100, 100, 200, 300, 500])
        step: dict = {"keys": keys, "duration_ms": hold_ms}
        if plan["mouse_fire"]:                          # aim somewhere and keep firing
            step["buttons"] = ["left"]
            step["x"] = rng.randrange(obs.info["width"])
            step["y"] = rng.randrange(obs.info["height"])
        # A second step that holds nothing releases the key, so the next press is a fresh one
        # (turn-based games need separate presses).
        return Action("sequence", {"steps": [step, {"keys": [], "duration_ms": 50}]})

    # ---- "has the screen stopped changing?" -------------------------------------------
    def _screen_still(self, obs: Observation) -> tuple[bool, bool]:
        """(completely still for STATIC_SECONDS, nearly still for NEAR_SECONDS)"""
        image = Image.open(io.BytesIO(obs.image))
        image.draft("L", (THUMB[0] * 2, THUMB[1] * 2))   # decode small: fast even at 1600x1000
        thumb = image.convert("L").resize(THUMB).tobytes()
        now = obs.elapsed_s
        self.thumbs.append((now, thumb))
        while now - self.thumbs[0][0] > NEAR_SECONDS + 0.3:
            self.thumbs.popleft()
        history = now - self.thumbs[0][0]
        recent = [old for t, old in self.thumbs if now - t <= STATIC_SECONDS + 0.3]
        static = history >= STATIC_SECONDS and not any(_changed(old, thumb) for old in recent)
        # sampling every 5th thumbnail (about 1 s apart) is enough for the slow check
        nearly = history >= NEAR_SECONDS and all(
            _mean_diff(old, thumb) < NEAR_DIFF for _, old in list(self.thumbs)[::5])
        return static, nearly

    # ---- trace --------------------------------------------------------------------------
    def _save_frame(self, obs: Observation) -> None:
        if obs.elapsed_s >= self.next_frame_save:
            (self.trace_dir / f"game{self.game_index}_t{obs.elapsed_s:06.1f}.jpg").write_bytes(obs.image)
            self.next_frame_save = obs.elapsed_s + SAVE_FRAME_EVERY_S

    def _log(self, record: dict) -> None:
        self.trace.write(json.dumps(record, default=str) + "\n")
        self.trace.flush()


def _changed(a: bytes, b: bytes) -> bool:
    """True if ANY cell changed clearly. (An average over the screen misses a small moving character.)"""
    return any(abs(x - y) > CELL_DIFF for x, y in zip(a, b))


def _mean_diff(a: bytes, b: bytes) -> float:
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)
