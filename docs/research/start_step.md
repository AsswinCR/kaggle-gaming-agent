# Start step: getting a game off its menu without the model

## What was built
- `agents/start_step.py`: a small class, `StartStep`. No game names, no per-game rules.
- `agents/vision_agent.py`: switch `GGA_START` (default 0 = unchanged behaviour). With 1, each step first asks
  `StartStep.next_action`; if it returns a probe, that is played and the model is NOT called (no 1.25 s wait either).
  Otherwise the normal model path runs. (Also a small import shim, because the agent file is loaded by path.)
- Ideas borrowed from the public notebook by nihilisticneuralnet and others (Kaggle): cycle start inputs, sweep clicks
  down the middle column from the top. Their menu-matching detector was NOT copied.

## How it works, in simple words
1. Each step the screenshot is shrunk to 64x40 grey and compared with the step before. "Moving" = more than 2% of cells changed.
2. In the first 30 s of a game, while the game has not clearly started, one probe is played every 5th step (1 s),
   the steps in between are `skip` so the effect of the probe can show. Probe order: Space, Enter, then clicks down the
   middle (y = 36%, 48%, 60%, 42%, 54%, 66%, 72%, 30%, ...), Space again, then four side clicks.
3. It stops (the model takes over) when a probe caused a big change (>8% of the screen in one step: a menu was left) and
   the screen then keeps moving, or tiny changes keep appearing while no probe is happening.
4. A moving screen alone does not stop it before 8 probes, because an animated title screen moves too (asteroid_capitalist).
5. After a new screen appears (big change), the sweep restarts from Space, so a second menu / rules page gets its own sweep.
6. Mid-game "rescue" (a fully frozen screen for 6 s starts up to 6 probes, max N times) exists but is OFF by default:
   `GGA_START_RESCUE=2` turns it on. Reason: pixel restart detectors hurt one team (0.36 -> 0.22), and with the
   FakeModel (which does nothing useful) it fired inside running games and clicked around, which a real model might not need.

## What I saw (1 minute, FakeModel, so scores mean nothing)
Trace = runs/<n>/trace/trace.jsonl; "model first acts" = when the start step handed over.

| game | menu? | without start step | with start step (final version, run) |
|---|---|---|---|
| off_line ("press space to start") | yes | model's first Space only at 8.6 s | Space at 1.0 s, game running, handed over at 2.4 s (064_start1h_off_line, baseline 039_start0_off_line) |
| asteroid_capitalist (PLAY button, animated background) | yes | FakeModel's lucky click hit PLAY at 5.8 s | probes Space, Enter, click y=36%, 48%, 60% -> PLAY hit at 5.0 s, handed over 5.4 s (061_start1h_asteroid_capitalist, baseline 041_start0_...) |
| blarglike (title "press any key") | yes | model's first Space at 8.6 s | Space at 1.0 s, game on screen, handed over 1.6 s (062_start1h_blarglike, baseline 043_start0_blarglike) |
| cavebots (PLAY / SETTINGS / CREDITS) | yes | FakeModel never hit PLAY: stuck in menus all minute (045_start0_cavebots) | click at y=36% hit PLAY at 3.0 s, in game, handed over 3.8 s (063_start1h_cavebots) |

Earlier iterations (runs 038-052, 053-060) are the versions I debugged with. What they taught:
- cavebots, first version: probes began at screen centre, which is SETTINGS, so it wandered into the settings page (044, 046).
  Fix: sweep from the top, 36% first.
- cavebots: a quiet game (only small animations) was not recognised as "started" and kept clicking in-game (046).
  Fix: the "tiny changes keep appearing away from probes" rule.
- asteroid_capitalist: the animated menu looked like a running game, so zero probes were played (050).
  Fix: need a big change or 8 probes before believing the game runs.
- With rescue on, bursts of Space/Enter/clicks fired in static in-game moments (047, 049). Now off by default.
- Every action was valid (harness status ok in all runs; the "problems" in the trace are only the FakeModel's deliberately
  broken replies, which are unchanged by this work). No crash.
- All four games have a menu. A game with no menu and a moving screen from t=0 pays up to 8 junk probes (about 8 s of 600).

## Limits
- Menus that need something else (a keypress of a named key, text entry, a double click, a button outside the swept
  columns, a drag) are not solved; the model still has to do those.
- It cannot tell "menu" from "level where nothing moves". Probes (Space/Enter/clicks) are mostly harmless but could
  e.g. dig a tile or fire a shot; first 30 s only, by design.
- Thresholds (2%, 8%, 30 s, 8 probes) were set on four games only.
- Game-over -> menu later in a game is NOT handled with the default settings (rescue off). In off_line the game over
  returned to the title and the rescue burst did restart it (047/048 runs) but that is untested with a real model.
- On Kaggle the agent file must ship `start_step.py` too, or the notebook builder must inline it (not touched: someone else
  owns `tools/build_kaggle_cells.py`). If the import fails the agent crashes at import, even with GGA_START=0.

## Recommendation
Yes, test with the real model on Kaggle, as a pure A/B: same notebook with GGA_START=1 vs 0. It cost nothing on all
four practice games and removed a 3-9 s delay / a total stall (cavebots) here. Expected gain is on hidden games where
the model stalls on a title screen; expected cost is small (a few seconds of probes). Keep `GGA_START_RESCUE` off for the
first test, and try it as a separate third run later.
