"""Our own score readers for the practice games.

Why this exists
---------------
The competition's real score readers are withheld from the dataset
(data/gga/readers/__init__.py ships an empty READERS dict), so local runs print
"score": null. But the harness still contains all the machinery that *uses* a
reader. If we supply readers of our own, the harness scores local runs exactly
the way the evaluation does: it reads the game's own variables, never pixels.

How a reader works (see data/gga/state.py)
------------------------------------------
A Reader names one of the game's JavaScript files and says how to patch it when
it is served to the browser. The patch defines a function,
globalThis.__ggaGroundTruthRead(), that returns {state, value}. The harness
polls it every animation frame and keeps the best value seen while the state is
"playing". Each patched file is pinned by its sha256 hash, so a reader can never
be applied to a file it was not written for.

These are OUR approximations of the hidden official readers. The numbers should
be close, but they are not guaranteed to match the leaderboard exactly.

Not covered: cavebots. It is compiled to WebAssembly (Go), so its score is not
a plain JavaScript variable we can read.
"""
from __future__ import annotations

import sys
import types

from gga import readers
from gga.state import Hook, Reader, reader_js

# ---- Off Line -------------------------------------------------------------------------
# script.js keeps `score` (ticks on the line) and shows floor(score / 10) on screen.
# gameScene.visible is true only while an attempt is being played.
OFF_LINE = Reader(
    game="off_line",
    hooks=(Hook(
        path="Racing/off-line/web_build/src/js/script.js",
        sha256="9a5bdb2ef5087c8f4d6561299d996147952642ac4634053018e41733282cce30",
        append=reader_js(
            "if (typeof gameScene === 'undefined' || !gameScene) return {state:'loading', value:0};"
            "return {state: gameScene.visible ? 'playing' : 'menu', value: Math.floor(score / 10)};"),
    ),),
    note="value is the on-screen score, floor(score / 10); best single attempt",
)

# ---- Asteroid Capitalist --------------------------------------------------------------
# app.js is a minified bundle. The score lives in a module-private object,
# `var x={score:0};`, which the page cannot see. We rewrite that one statement so the
# object is also reachable as globalThis.__acState.
ASTEROID = Reader(
    game="asteroid_capitalist",
    hooks=(Hook(
        path="Action/asteroid-capitalist/web_build/dist/app.js",
        sha256="9e2953a511d63e12c5d0171b58750d8dce6f6f8660d184d558fbcfb80057fefb",
        replace=(("var x={score:0};", "var x={score:0};globalThis.__acState=x;"),),
        append=reader_js(
            "const s = globalThis.__acState;"
            "if (!s) return {state:'loading', value:0};"
            "return {state:'playing', value: s.score};"),
    ),),
    note="value is dollars in the current life-run (reset when a new run starts); best run",
)

# ---- Blarglike ------------------------------------------------------------------------
# A GameMaker HTML5 export: game globals live on a top-level `global` object.
BLARGLIKE = Reader(
    game="blarglike",
    hooks=(Hook(
        path="Adventure/blarglike/web_build/html5game/Blarglike.js",
        sha256="99b7a2a6ed3fca7d63fd2b5b0fc235f1ffc8fa9362e118f80bc230706bd15a17",
        append=reader_js(
            "const G = (typeof global !== 'undefined') ? global : null;"
            "if (!G || typeof G.gmlplayer_score !== 'number') return {state:'loading', value:0};"
            "return {state:'playing', value: G.gmlplayer_score,"
            " details:{floor: G.gmlplayer_floor, nutrients: G.gmlplayer_nutrients}};"),
    ),),
    note="value is the game's own player_score (floor x nutrients)",
)

LOCAL_READERS = {r.game: r for r in (OFF_LINE, ASTEROID, BLARGLIKE)}


def install() -> None:
    """Register our readers with the harness, without editing anything in data/."""
    readers.READERS.update(LOCAL_READERS)
    # The harness imports gga.readers.pause whenever a game has a reader. That module is
    # withheld too. It handles in-game pause menus; we provide a stand-in that does nothing.
    pause = types.ModuleType("gga.readers.pause")
    pause.without_pause = lambda reader: reader
    pause.pause_input_script = lambda game_id: None
    sys.modules["gga.readers.pause"] = pause
    readers.pause = pause
