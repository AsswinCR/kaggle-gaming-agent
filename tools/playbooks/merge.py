"""Merge-puzzle playbook (2048 and its clones): the corner strategy, with no model.

The fixed cycle Down, Left, Down, Left, Down, Left, Down, Up (never Right) is the one the coach wrote in our best
2048 run (0.682 against 0.248 for a "smart" program, journal 66). When the board stops changing (no key moves it),
it taps Right once and then Left, to free the board, before the agent's frozen-screen check (8 still calls) hands
the game back. Keys come from the brief: arrow keys unless only WASD is mentioned.
"""
import numpy as np

CYCLE = ("down", "left", "down", "left", "down", "left", "down", "up")


def make(brief):
    c = brief.get("controls", "").lower()
    wasd = "wasd" in c and "arrow" not in c
    key = {"down": "s", "left": "a", "up": "w", "right": "d"} if wasd else \
        {"down": "ArrowDown", "left": "ArrowLeft", "up": "ArrowUp", "right": "ArrowRight"}

    def control(s):
        m = s.mem
        cur, prev = s._cur, s._prev
        still = prev is not None and prev.shape == cur.shape and \
            int((np.abs(np.asarray(cur, np.int16) - np.asarray(prev, np.int16)).max(-1) > 30).sum()) < 4
        m["still"] = m.get("still", 0) + 1 if still else 0
        if m["still"] == 3:
            return "tap " + key["right"]
        if m["still"] == 4:
            return "tap " + key["left"]
        i = m["i"] = m.get("i", -1) + 1
        return "tap " + key[CYCLE[i % len(CYCLE)]]

    return control
