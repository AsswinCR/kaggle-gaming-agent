"""A generic "start step": get a game off its title / menu / game-over screen without asking the model.

Why: many games open on a menu ("press Space", "click PLAY"). A vision model can spend its whole
game looking at the menu and pressing the wrong thing. So for the first seconds we simply try a
short list of cheap inputs one after another, and stop as soon as the game is clearly running.

How it works, in plain words:
  1. Every step we shrink the screenshot to a tiny grey picture (64 x 40) and compare it with the one
     before. "Busy" means more than 2% of the tiny picture's cells changed. "Static" means almost none did.
  2. While the game is young (first START_WINDOW_S seconds) and the screen is static, we send one probe
     (press Space, press Enter, click the middle, click a column of likely button spots...) every 5th step,
     leaving 4 steps for the effect to show up.
  3. If the screen then turns busy and stays busy for a few steps, the game is playing: we stop and the
     model takes over. If the screen only changes once and goes still again (menu -> rules page),
     we keep probing.
  4. Later in the game, only a long, completely frozen screen (RESCUE_STATIC_S seconds of zero change)
     wakes it up again, for a few probes only, and only twice per game. That is the game-over / stuck case.
     Research showed that pixel-based restart detectors can hurt (0.36 -> 0.22 for one team), so this
     part is deliberately slow and small.

No game names and no per-game rules. The idea of cycling start inputs borrows from the public notebook
by nihilisticneuralnet and others (Kaggle), which sweeps a grid of clicks down the middle of the screen.
"""
from __future__ import annotations

import os

from PIL import Image

THUMB = (64, 40)
CELL_DIFF = 10                # a grey level must move this much (of 255) to count as a change
BIG = 0.08                    # a change this large in one step: a different screen, not an animation
BUSY = 0.02                   # share of cells changed between two steps that counts as "moving"
STATIC = 0.002                # at or below this the screen counts as "not changing"
START_WINDOW_S = 30.0         # probe only in the first seconds of a game
PROBE_EVERY = 5               # one probe per this many steps (the others are skipped to watch the effect)
BUSY_STEPS_TO_STOP = 4        # this many busy steps in a row = the game is running
ALIVE_STEPS_TO_STOP = 2       # or: this many small-but-nonzero changes in a row, a calm while after a probe...
MIN_PROBES_FOR_ALIVE = 3      # ...once at least this many probes were played (an animated menu is not a game)
ANIMATED_PROBES = 8           # a moving screen with no big change yet may be an animated menu: still play this many probes
CLEAN_AFTER_PROBE = 3         # steps after a probe before a change is not the probe's own effect
RESCUE_STATIC_S = 6.0         # a frozen screen this long (mid game) restarts probing...
RESCUE_PROBES = 6             # ...for this many probes...
RESCUE_BURSTS = int(os.environ.get("GGA_START_RESCUE", "0"))   # ...at most this many times per game; 0 (off) until tested with the real model

# The probes, most likely first. Coordinates are on the model's 0-999 grid (the agent converts them).
PROBES = [
    {"tool": "press_key", "params": {"key": "Space"}},
    {"tool": "press_key", "params": {"key": "Enter"}},
    # then clicks down the middle column, from the top: a menu lists its main button first, and the
    # centre of the screen is often a second button (Settings...) rather than the start one
    *[{"tool": "click", "params": {"x": 500, "y": y}} for y in (360, 480, 600, 420, 540, 660, 720, 300, 780, 840)],
    {"tool": "press_key", "params": {"key": "Space"}},
    *[{"tool": "click", "params": {"x": x, "y": y}} for x in (300, 700) for y in (400, 600)],
]


class StartStep:
    def __init__(self) -> None:
        self.prev: bytes | None = None
        self.step_no = 0
        self.probe_i = 0
        self.busy_run = 0            # busy steps in a row
        self.alive_run = 0           # calm-but-changing steps in a row, counted away from probes
        self.since_probe = 99
        self.big_seen = False        # a screen change of more than 8% happened (a menu was left or replaced)
        self.probes_played = 0
        self.started = False         # True once we saw the game running
        self.frozen_since: float | None = None
        self.bursts = 0
        self.rescue_left = 0         # probes left in the current rescue burst
        self.log: list[dict] = []    # what happened, for the research notes

    def _change(self, picture: Image.Image) -> float:
        thumb = picture.convert("L").resize(THUMB).tobytes()
        old, self.prev = self.prev, thumb
        if old is None:
            return 1.0
        return sum(abs(a - b) > CELL_DIFF for a, b in zip(old, thumb)) / len(thumb)

    def next_action(self, obs, picture: Image.Image) -> dict | None:
        """A probe {"tool", "params"} to play instead of asking the model, or None to let the model act."""
        self.step_no += 1
        change = self._change(picture)
        t = obs.elapsed_s
        if self.step_no == 1:
            change = 0.0                                # nothing to compare the first picture with
        if change > BIG:
            self.big_seen = True           # a big one-off change: a new screen, so sweep again from the top
            self.probe_i = 0
        self.busy_run = self.busy_run + 1 if change > BUSY else 0
        self.since_probe += 1
        if self.since_probe >= CLEAN_AFTER_PROBE:       # a tiny change that no probe just caused: the game moves by itself
            self.alive_run = self.alive_run + 1 if change > STATIC else 0
        # Moving pictures only count as "the game runs" after a big change, or after enough probes
        # (an animated title screen moves too, and must still get its chance).
        believable = self.big_seen or self.probes_played >= ANIMATED_PROBES
        if self.alive_run >= ALIVE_STEPS_TO_STOP and self.probes_played >= MIN_PROBES_FOR_ALIVE and self.big_seen:
            self.busy_run = BUSY_STEPS_TO_STOP
        if self.busy_run >= BUSY_STEPS_TO_STOP and believable and not self.started:
            self.started = True
            self.log.append({"event": "game_running", "t": round(t, 2)})
        if self.busy_run >= BUSY_STEPS_TO_STOP and believable:
            self.rescue_left = 0                       # moving again: stop any rescue burst
        if change <= STATIC:
            self.frozen_since = t if self.frozen_since is None else self.frozen_since
        elif change > BUSY:
            self.frozen_since = None

        active = False
        if t <= START_WINDOW_S and not self.started:
            active = True
        elif self.rescue_left > 0:
            active = True
        elif (self.started or t > START_WINDOW_S) and self.frozen_since is not None \
                and t - self.frozen_since >= RESCUE_STATIC_S and self.bursts < RESCUE_BURSTS:
            self.bursts += 1
            self.rescue_left = RESCUE_PROBES
            self.frozen_since = None
            self.probe_i = 0
            self.log.append({"event": "rescue", "t": round(t, 2)})
            active = True
        if not active or (self.busy_run >= 2 and believable):          # the screen is moving: leave it to the model
            return None
        if self.step_no % PROBE_EVERY:
            return {"tool": "skip", "params": {}}      # wait and watch the effect of the last probe
        probe = PROBES[self.probe_i % len(PROBES)]
        self.probe_i += 1
        self.probes_played += 1
        self.since_probe = 0
        if self.rescue_left:
            self.rescue_left -= 1
        self.log.append({"event": "probe", "t": round(t, 2), **probe})
        return {"tool": probe["tool"], "params": dict(probe["params"])}
