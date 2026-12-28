# Design: shooter autopilot ("ours4")

**Status:** design only. Nothing is built or submitted yet. It comes from the practice test in journal entry 57.

## The problem in one line
On fast games (shooters, dodging, platformers) we score close to 0: radius_raid 0.02, zero_volt_x 0.06, space_huggers 0.04, and Asteroid Capitalist 0.14. The model needs about 0.2–0.3 s per move, so it can't dodge in time (journal entries 54–55).

## What we already have (checked in the code)
Our agent (goodpjw v27 + ours2) **already has a fast path**:
- The coach (the slow model) can write `CODE:`, a small Python `control(s)` function.
- It runs every 0.2 s between replies, with no model.
- Its tools are:
  - `s.me()`: the player, found by "the thing that moves when we press keys";
  - `s.find(colour)`;
  - `s.moving()`: things that changed;
  - `s.nearest`, `s.lead`: where a moving thing will be;
  - `s.see(name)`: an object the coach boxed.
- The coach's instructions even say "shooters → write CODE".

Even so, shooters still score about 0. Writing a working controller from scratch, blind, in one reply is hard. The likely failures are wrong colours (so `find` returns nothing), errors (the controller is dropped after 3), the coach not writing CODE at all, or the controller expiring after 75 s. **We don't yet know which one it is.** The logs only show totals, not a breakdown per game.

## The idea
Don't ask the coach to *write* a shooter controller. **Ship one we wrote ourselves**, a fixed "autopilot", and have the coach fill in only **one short line** about the controls:

```
SHOOTER: move=arrows fire=space aim=mouse player=ship
```

| field | choices |
|---|---|
| move | arrows / wasd / mouse / none |
| fire | space / z / x / mouse / auto (the game fires by itself) |
| aim | mouse / facing (you shoot the way you move) / none |
| player | the coach's OBJECTS name for the player (optional) |

Picking from a menu is much easier for the coach than writing code. If the line is missing, nothing changes: the agent behaves exactly like ours2.

## What the autopilot does every 0.2 s (no model)
1. **Find me.** Use `s.me()`. If that's unsure, use the coach-boxed player (`s.see(player)`), then the last known spot. At the start it makes small left/right/up/down moves so `s.me()` can lock on.
2. **Find dangers.** Things that move (`s.moving()`), skipping static HUD parts and skipping me. Predict where each will be in 0.2 s (`s.lead`).
3. **Dodge.** Each danger near me pushes me away, more strongly when it's closer. A weak pull back toward a "home" area stops me getting pinned in a corner (a known failure). Turn the push into keys, e.g. ArrowLeft+ArrowUp, or a mouse point if move=mouse.
4. **Shoot.** Always hold the fire key (or click). If aim=mouse, point at the nearest target where it will be.
5. **Hand back** to the coach on a menu or game-over screen, using the existing "screen not changing → hand back" rule. The coach re-confirms SHOOTER in each reply. If it stops saying it (a level changes into a puzzle, say), the autopilot stops.

This is the Asteroid Capitalist scripted solver's idea (hold fire, aim at the nearest enemy with lead, dodge by threat), made generic: no colours or sizes from one game.

## Why this shouldn't hit the "reflexes hurt" trap
Another team lost 0.06 with reflexes that override the model everywhere (entry 56). Ours is **switched on only by the coach**, and only for games it calls shooters. On every other game the code path is unchanged.

## Logging added alongside (so we learn why it does or doesn't work)
These counters go per game into the bench results:
- seconds the coach's own controller ran;
- times the coach wrote CODE;
- controller drops, by reason (error / slow / still / expired);
- seconds the autopilot ran;
- times the coach wrote SHOOTER.

## Test plan
1. **Mac, free, no model.** Force the autopilot on and play Asteroid Capitalist (a local sample game) with controls set by hand. Compare it with "hold fire, no dodging". Measure: survival time, score, and how often `s.me()` finds the ship. If the practice pack were on the Mac, the same check would also run on radius_raid, zero_volt_x and space_huggers. **That needs a download**, so ask first.
2. **Kaggle bench (about 3 h of GPU).** Play ours2 and ours2+autopilot on those 4 games, 2 rounds each (16 games). It **passes** if the 4-game mean rises by at least 0.05 and no game drops by more than 0.03.
3. If it passes, run all 14 practice games once to check that nothing else got worse. Only then consider a submission (with the user's yes).

## Open questions
- What are the real controls of radius_raid, zero_volt_x and space_huggers? The game briefs in the pack say. We haven't read them yet, so they're unknown for now.
- Platformers need jumps over gaps, and dodging alone won't do that. space_huggers is in the test so we find out, but a platformer module may need to be a separate step.
