# Why Blarglike scores 1 (and what to change)

Labels: [V] verified in code, traces or screenshots. [G] guess, not tested.

## 1. What the game requires [V]
- Top-down dungeon, 30 x 20 tiles, turn based. One arrow key press = one tile step. The step animates for a few frames, and presses made during the animation are ignored (games.json, game code `scr_move_player` checks `gml_moving`).
- Every move costs 1 battery, even bumping a wall. Start: 50. Battery pickups (orange) and flowers (the pink "bugs", they wander randomly after each of your moves) refill it and give nutrients. At 0 the run ends; R restarts.
- Score = floor x nutrients. Both start at 1, so doing nothing scores 1 (the "1, 1, 1" we see). Score only grows by collecting flowers (nutrients) and taking the stairs (floor). Reference human score: 902.
- The HUD (top line) shows Battery / Nutrients / Floor / Score as text. The map is the same every run ("Daily Run: 20260101").
- The player is a small yellow robot. The exit is a pale-blue stairs icon that looks much like the wall tiles. Both are about 32 px in a 1600x1000 frame. The agent downsizes to 768 px, so they are about 15 px: hard for a vision model to find. (Seen in runs/035 screenshot.)

## 2. What the public solver shows [V]
(kaggle/qwen_timing_notebook.ipynb, blarglike.py by huikang)
- It does NOT use one action per look. It reads the 30x20 grid from pixels, plans a route, and sends up to 8 moves at once as a timed program: each step presses one arrow for 1 frame, then 1 frame of nothing (more if presses get dropped). It then skips until the program ends and looks at the settled grid.
- So "1 press = 1 move, but presses every 2 frames all register" is confirmed by a working solver.
- It plans a tour (flowers, batteries, exit) around the battery, because the battery is the real limit, not time.

## 3. What our Gemma agent probably does wrong
1. **Too few moves per decision [V by arithmetic, G on effect].** One action per 1.4 s and each action is one move: about 43 moves a minute. Exit and flowers are often 10-25 tiles away, and flowers wander. In the 1-minute test, even perfect play reaches about one stairs. The real game is 10 minutes (about 430 moves) but still one move per 1.4 s wastes the game's wait time. This is a likely main cause, but our Kaggle 1-minute numbers (1,1,1 and 2,2,2) overstate the problem; the full-length submission score for Blarglike is unknown to us.
2. **Cannot see the small things [G].** Yellow robot and stairs are about 15 px after downsizing; the stairs blend with walls. A model that cannot say where it is and where the exit is cannot navigate. We have no real Gemma trace saved locally to check (the local runs are the fake model).
3. **Held keys vs taps [G, partly V].** `press_key` is a 100 ms tap (V, protocol.py). `sequence` keeps keys held until the next action (V). In this game a held key gives one move, not repeated moves, because the game uses key-press events (V from `KeyPress_37..40`). Danger: after a held arrow, pressing the same arrow again may not register as a new press because it is already down (G). Our rules text offers `sequence` as the way to move, which is the risky one.
4. **Start screen [G].** "Press any key" works with press_key, and the brief says so. Likely fine; game over needs R, which only the brief says.
5. **No long plan [G].** Each reply only sees one screenshot, no memory (memory was off since it hurt Off Line). The model re-decides every step with no route, so it can oscillate. Walls are bumped at battery cost.
6. **Misreading score timing [V].** Score does not rise until a flower or the stairs, so there is no feedback that tells the model it is doing well.

## 4. Which of these are shared by hidden games
Likely shared (turn-based or grid games, roguelikes, puzzles, anything where one step = one key press):
- One tiny action per 1.4 s when the game would accept a queue of inputs (#1). Strongest generic lesson.
- Small sprites on a large board in a downsized screenshot (#2).
- Delayed score: reward only at milestones (#6).
- Needing a plan longer than one move (#5).
Probably Blarglike-only: the R restart, the daily seed, the battery rule.

## 5. Generic fixes, ranked by expected value / cost
**A. Let the model reply with a short move list, and expand it in code (high value, low cost).**
Add to RULES a fourth action, e.g. `{"tool":"moves","keys":["ArrowRight","ArrowRight","ArrowUp"]}` (up to about 6-8 keys). In `agents/vision_agent.py` convert it to the `sequence` the solver already proves works: press 1 frame, release 1-2 frames, repeat, end with an empty-keys step, then skip until it finishes. Generic: it helps any game where discrete taps matter (grid games, menus, typing, combos). Test: run the 1-minute local game with a real model on Kaggle (Gemma, Blarglike plus Off Line plus Asteroid as control) and compare raw scores; or a free full-length submission and compare the Blarglike score. Risks: wasted moves if the plan is bad (battery is spent), so cap at about 5; no change for real-time games, so check they do not get worse.

**B. Make the screen readable (medium value, medium cost).**
Send the full-resolution frame (or a 2x crop of the playfield) instead of a 768 px thumbnail, and ask the model in the rules to name where its character and the goal are before acting. Generic: small sprites occur in many games. Cost: slower replies (more tokens). Test: replay saved frames offline, asking Gemma "where is the yellow robot and the stairs", and compare to the real positions; then time the reply.

**C. Tell the model one key press is one step, and that held keys do not repeat (low cost, uncertain value).**
Short wording in the rules: "In turn-based games, use press_key; a key that stays down gives only one step; wait for the animation before the next press." Test: A/B in a submission. Prefer folding it into A so there is only one change per submission.

**D. A tiny "route memory" (low-medium value, risky).**
Keep the model's last plan and tell it "your plan was X, executed up to Y". Memory already hurt Off Line, so only enable it inside the moves action, not globally.

## 6. Suggested next step
Do A alone, with B as the second experiment, one change per submission (submissions are free, noise about 0.02, entry 16). Also save a real Gemma trace on Kaggle for Blarglike (frames plus replies) to turn the guesses in section 3 into facts; it costs about one minute of GPU.
