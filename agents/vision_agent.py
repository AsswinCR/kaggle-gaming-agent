"""Agent 3: a vision model that can remember what it just tried, and see what is moving.

Based on the host's "GGA Starter: Gemma 4 31B on Transformers" (Apache 2.0): the same
rules text, the same 0-999 coordinates, the same reply format and reply time. Two things
are new, each with its own switch so each can be tested alone.

MEMORY (GGA_MEMORY, how many actions; 0 is off). The starter tells the model only its previous action. This agent lists
its last few actions and how much of the screen changed after each one, so the model has
a chance to notice "I clicked there three times and nothing happened".

MOTION (GGA_MOTION, how many seconds back; 0 is off). One still picture cannot show which
way things move. With motion on, the model also gets a picture from a moment earlier.

The model is plugged in from outside, so the same file runs in two places:
  - on Kaggle: vision_agent.set_model(ask), where ask(images, system, user, start) -> reply text
  - on the Mac: no model is set, so FakeModel answers. It is NOT intelligent. It returns
    canned replies, some deliberately broken, to test everything around the model.

HELD (GGA_HELD, 1 is on). The starter's rules say a sequence holds keys "until your next action". The harness
actually keeps them held through click, move and press_key too, until a new sequence changes them, and the starter
never shows what is held. With HELD on, the rules say so and each turn lists the keys and buttons really down.
With HELD, MEMORY and MOTION off, the agent behaves like the starter, which is the baseline to compare against.

MOVES (GGA_MOVES, the most keys in one reply; 0 is off). One reply is one action, about one every 1.4 s, so in a
game where one key press is one step (a grid, a menu) the agent takes about 43 steps a minute. With MOVES on the model
may reply {"tool":"moves","params":{"keys":[...]}}: the keys are tapped one after another as a single timed sequence
(press 2 frames, release 2 frames, as the public Blarglike solver does), and while it plays the agent answers skip
without asking the model.
"""
from __future__ import annotations

import io
import json
import os
import random
import time
from collections import deque
from pathlib import Path

from PIL import Image

from gga.protocol import Action, validate

try:
    from start_step import StartStep
except ImportError:                       # imported by file path, so look beside this file
    try:
        import importlib.util as _u
        _spec = _u.spec_from_file_location("start_step", Path(__file__).with_name("start_step.py"))
        _mod = _u.module_from_spec(_spec)
        _spec.loader.exec_module(_mod)
        StartStep = _mod.StartStep
    except (ImportError, FileNotFoundError, AttributeError):
        StartStep = None                  # no start_step.py shipped: the agent still works, without a start step

MEMORY = int(os.environ.get("GGA_MEMORY", "0"))                # how many past actions to show (0: off)
HELD = int(os.environ.get("GGA_HELD", "1"))                    # tell the model what is held (0: starter wording)
MOTION = float(os.environ.get("GGA_MOTION", "0"))               # show a picture from this many seconds ago (0: off)
START_STEP = int(os.environ.get("GGA_START", "0"))               # try cheap start inputs on menus, no model (0: off)
MOVES = int(os.environ.get("GGA_MOVES", "0"))                   # most keys in one "moves" reply (0: off)
PRESS_FRAMES, GAP_FRAMES = 2, 2                                  # a moves tap: key down this long, then up this long
REPLY_SECONDS = float(os.environ.get("GGA_REPLY_SECONDS", "1.25"))
START = '{"tool":"'                                           # the reply's first characters, written by us
THUMB = (64, 40)
CELL_DIFF = 10
SAVE_FRAME_EVERY_S = 5.0

RULES = '''You play a real-time browser game from screenshots. The game keeps running while you decide.
Goal: the highest score described in the brief. Reply with one JSON action:

{"tool":"click","params":{"x":500,"y":500}}
    left click at x, y
{"tool":"move","params":{"x":500,"y":500}}
    move the pointer to x, y without clicking
{"tool":"press_key","params":{"key":"Space"}}
    press a key once
{"tool":"sequence","params":{"steps":[{"keys":["w","a"],"buttons":["left"],"x":500,"y":500,"duration_ms":0}]}}
    keep these keys and the left mouse button down, with the pointer at x, y, until your next action
    (keys or buttons may be empty lists)

Coordinates are on a 0-999 grid over the image: x from 0 (left edge) to 999 (right edge), y from 0 (top edge)
to 999 (bottom edge). If a menu or game-over screen shows, start the game the way the brief or the screen says.'''

MEMORY_RULES = '''

You are also shown your recent actions, oldest first, and how much of the screen changed after each.
If an action changed nothing, do not repeat it: try something different.'''

MOTION_RULES = '''

You get two screenshots: the first from a moment ago, the second from now. Compare them to see what is moving,
which way and how fast, and act for where things are going. Coordinates are always on the second screenshot.'''

HELD_RULES = '''

Held keys and buttons stay down after your action, even when it is a click, move or press_key, until a sequence changes them.
You are told what is down now. To let go of everything, send a sequence with empty keys and buttons.'''

MOVES_RULES = '''

You may also reply with several key taps at once:
{{"tool":"moves","params":{{"keys":["ArrowRight","ArrowRight","ArrowUp"]}}}}
    tap these keys one after another, one press each, at most {n} (anything held is let go first).
    Use it where one key press is one step or one menu choice, to walk several steps in one reply.'''

_model = None


def set_model(ask) -> None:
    """Plug in the real model: ask(images, system, user, start) -> the reply text after `start`."""
    global _model
    _model = ask


class FakeModel:
    """Canned replies for testing the plumbing without a GPU. Plays badly on purpose."""

    GOOD = ['press_key","params":{"key":"Space"}}',
            'click","params":{"x":500,"y":625}}',
            'sequence","params":{"steps":[{"keys":["ArrowUp"],"buttons":["left"],"x":300,"y":300,"duration_ms":0}]}}',
            'sequence","params":{"steps":[{"keys":["ArrowLeft"],"buttons":[],"duration_ms":0}]}}']
    BAD = ['click","params":{"x":500',                        # cut off
           'jump","params":{}}',                              # no such tool
           'press_key","params":{"key":"NotAKey"}}',          # no such key
           'click","params":[1,2]}',                          # wrong shape
           'sequence","params":{"steps":[5]}}',               # wrong shape inside
           'I would press Space here.']                       # not JSON

    MOVES_GOOD = ['moves","params":{"keys":["ArrowRight","ArrowRight","ArrowDown"]}}',
                  'moves","params":{"keys":["ArrowUp","ArrowUp","ArrowUp","ArrowLeft","ArrowLeft","ArrowUp","ArrowUp","ArrowUp","ArrowUp"]}}']
    MOVES_BAD = ['moves","params":{"keys":[]}}',               # nothing to press
                 'moves","params":{"keys":"ArrowUp"}}',         # not a list
                 'moves","params":{"keys":["NotAKey"]}}']       # no such key

    def __init__(self) -> None:
        self.rng = random.Random(int(os.environ.get("GGA_SEED", "0")))
        self.good = self.GOOD + (self.MOVES_GOOD * 2 if MOVES else [])
        self.bad = self.BAD + (self.MOVES_BAD if MOVES else [])

    def __call__(self, images, system, user, start) -> str:
        return self.rng.choice(self.good if self.rng.random() < 0.8 else self.bad)


def to_pixels(params: dict, width: int, height: int) -> dict:
    """Scale the model's 0-999 coordinates to the game's real pixels."""
    for target in [params, *params.get("steps", [])]:
        if target.get("x") is not None and target.get("y") is not None:
            target["x"] = min(max(int(target["x"]), 0), 999) * (width - 1) // 999
            target["y"] = min(max(int(target["y"]), 0), 999) * (height - 1) // 999
    return params


class Agent:
    def __init__(self) -> None:
        self.ask = _model or FakeModel()
        self.last_elapsed = float("inf")
        self.game_index = 0
        self.thought_s = 0.0
        self.last_action = "none"
        self.trace_dir = Path(os.environ.get("GGA_TRACE_DIR", "trace"))
        self.trace_dir.mkdir(parents=True, exist_ok=True)
        self.trace = (self.trace_dir / "trace.jsonl").open("a")
        self._new_game()

    def _new_game(self) -> None:
        self.turn = 0
        self.last_action = "none"
        self.memory: deque[tuple[float, str, str]] = deque(maxlen=MEMORY or 1)   # (time, action, what followed)
        self.latest: tuple[float, str] | None = None      # the last action: its effect is not visible yet
        self.waiting: tuple[float, str] | None = None     # the one before it: its effect shows in this screenshot
        self.thumb: bytes | None = None
        self.next_frame_save = 0.0
        self.starter = StartStep() if START_STEP and StartStep else None
        self.tapping = False                              # a moves sequence of ours may still be playing

    def step(self, obs, tools) -> Action:
        began = time.time()
        if obs.elapsed_s < self.last_elapsed:
            self.game_index += 1
            self._new_game()
        self.last_elapsed = obs.elapsed_s
        self.turn += 1

        picture = Image.open(io.BytesIO(obs.image)).convert("RGB")
        self._remember(obs, picture)
        probe = self.starter.next_action(obs, picture) if self.starter else None
        if probe:                                          # start step: a plain input, no model call
            self.earlier = None
            action = Action(probe["tool"], to_pixels(probe["params"], obs.info["width"], obs.info["height"]))
            raw = json.dumps(probe)
            self.last_action = raw
            self.latest = (obs.elapsed_s, "(start probe) " + raw if probe["tool"] != "skip" else "(waiting)")
            self.thought_s = time.time() - began
            self._log(obs, "start step", raw, action, None)
            return action
        if self.tapping and getattr(obs, "program_left_s", 0.0) > 0.05:   # our taps are still playing: let them finish
            self.earlier = None
            self.thought_s = time.time() - began
            self._log(obs, "moves still playing", "", Action("skip"), None)
            return Action("skip")
        self.tapping = False
        picture.thumbnail((768, 768))
        self.earlier = self._earlier(obs)
        images, system, user = [picture], RULES + (HELD_RULES if HELD else "") + (MEMORY_RULES if MEMORY else ""), self._prompt(obs)
        if MOVES:
            system += MOVES_RULES.format(n=MOVES)
        if self.earlier:
            then = Image.open(io.BytesIO(self.earlier[1])).convert("RGB")
            then.thumbnail((768, 768))
            images, system = [then, picture], system + MOTION_RULES
            user = f"The first screenshot is from {self.earlier[0]:.2f} s before the second.\n" + user
        raw = START + self.ask(images, system, user, START)
        action, problem = self._parse(raw, obs)
        self.tapping = action.tool == "sequence" and raw.startswith(START + "moves")

        # What the model is told it did: the reply itself, as in the starter.
        self.last_action = raw
        self.latest = (obs.elapsed_s, "(unreadable reply, nothing played)" if problem else _compact(raw))
        self.thought_s = time.time() - began
        self._log(obs, user, raw, action, problem)
        time.sleep(max(0.0, REPLY_SECONDS - self.thought_s))
        return action

    # ---- motion -----------------------------------------------------------------------
    def _earlier(self, obs) -> tuple[float, bytes] | None:
        """(how long ago, jpeg) of the past frame closest to MOTION seconds ago; None if off or there is none."""
        past = [(obs.elapsed_s - t, jpeg) for t, jpeg in [*obs.history, *obs.frames] if obs.elapsed_s - t > 0.01]
        return min(past, key=lambda p: abs(p[0] - MOTION)) if MOTION and past else None

    # ---- memory -----------------------------------------------------------------------
    def _remember(self, obs, picture) -> None:
        """Credit the change since the last screenshot to the action that could have caused it.

        A screenshot is drawn BEFORE the inputs that take effect at its moment. So the screenshot
        right after an action does not show its effect; the one after that does. The change we see
        now therefore belongs to the action before last, not to the last one.
        """
        thumb = picture.convert("L").resize(THUMB).tobytes()
        if self.waiting and self.thumb:
            changed = sum(abs(a - b) > CELL_DIFF for a, b in zip(self.thumb, thumb)) / len(thumb)
            effect = "nothing changed" if changed == 0 else f"{max(1, round(100 * changed))}% of the screen changed"
            self.memory.append((*self.waiting, effect))
        if self.latest and (obs.last_action or {}).get("ok") is False:
            self.latest = (self.latest[0], self.latest[1] + " (refused by the game)")
        self.waiting, self.latest, self.thumb = self.latest, None, thumb

    @staticmethod
    def _held_line(obs) -> str:
        held = getattr(obs, "held", None) or {}
        keys, buttons = held.get("keys") or [], held.get("buttons") or []
        return "Held down now: " + (", ".join([*keys, *(f"{b} mouse button" for b in buttons)]) or "nothing") + "\n"

    def _prompt(self, obs) -> str:
        brief = f"Brief: {obs.info['description']} Controls: {obs.info['controls']}\n"
        if HELD:
            brief += self._held_line(obs)
        if not MEMORY:
            return brief + f"Previous action: {self.last_action}. Your action:"
        lines = [f"- {obs.elapsed_s - t:.1f} s ago: {act} -> {effect}" for t, act, effect in self.memory]
        if self.waiting:
            lines.append(f"- just now: {self.waiting[1]} -> effect not visible yet")
        return brief + "Recent actions:\n" + ("\n".join(lines) or "- none yet") + "\nYour action:"

    # ---- reply -> action ----------------------------------------------------------------
    def _parse(self, raw: str, obs) -> tuple[Action, str | None]:
        """A readable, valid action, or skip and the reason."""
        width, height = obs.info["width"], obs.info["height"]
        try:
            choice = json.JSONDecoder().raw_decode(raw)[0]
            if MOVES and choice["tool"] == "moves":
                choice = {"tool": "sequence", "params": {"steps": taps(choice["params"]["keys"])}}
            params = to_pixels(choice["params"], width, height)
            validate(choice["tool"], params, width, height)     # the harness's own check
            return Action(choice["tool"], params), None
        except (ValueError, TypeError, KeyError, AttributeError) as error:
            return Action("skip"), f"{type(error).__name__}: {error}"[:200]

    # ---- trace ----------------------------------------------------------------------------
    def _log(self, obs, user, raw, action, problem) -> None:
        if obs.elapsed_s >= self.next_frame_save:
            (self.trace_dir / f"game{self.game_index}_t{obs.elapsed_s:06.1f}.jpg").write_bytes(obs.image)
            if self.earlier:
                (self.trace_dir / f"game{self.game_index}_t{obs.elapsed_s:06.1f}_before.jpg").write_bytes(self.earlier[1])
            self.next_frame_save = obs.elapsed_s + SAVE_FRAME_EVERY_S
        self.trace.write(json.dumps({
            "game": self.game_index, "turn": self.turn, "elapsed_s": round(obs.elapsed_s, 2), "frame": obs.frame,
            "earlier_s": round(self.earlier[0], 3) if self.earlier else None, "prompt": user, "reply": raw, "problem": problem,
            "action": {"tool": action.tool, "params": action.params},
            "thought_s": round(self.thought_s, 3)}) + "\n")
        self.trace.flush()


def taps(keys) -> list[dict]:
    """A moves reply's keys as one sequence: each key down PRESS_FRAMES, then nothing GAP_FRAMES, then all up."""
    if not isinstance(keys, list) or not keys or not all(isinstance(k, str) for k in keys):
        raise ValueError("moves needs a non-empty list of key names")
    steps = []
    for key in keys[:MOVES]:                              # a longer plan is cut, not refused
        steps += [{"keys": [key], "duration_frames": PRESS_FRAMES}, {"keys": [], "duration_frames": GAP_FRAMES}]
    return steps + [{"keys": [], "duration_frames": 0}]


def _compact(raw: str) -> str:
    """The reply's first JSON object without anything the model wrote after it."""
    end = json.JSONDecoder().raw_decode(raw)[1]
    return raw[:end]
