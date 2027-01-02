# Learning Journal — Generalist Gaming Agent

A running record of what we did, why, and what we learned. Newest entries go at the bottom. Each entry has the same shape: what we did, how to repeat it, and what it taught us.

---

## Entry 1 — 15 December 2026 — Setup and the first run

### What we did

1. Created an isolated Python environment for the project.
2. Downloaded and unpacked the competition dataset.
3. Read the agent interface (`data/gga/protocol.py`) and the host's template agent (`data/submission/agent.py`).
4. Wrote our own first agent and ran it on a practice game for one minute.

### Project layout

| Path | What it is |
|---|---|
| `docs/COMPETITION.md` (was `README.md` until entry 7) | Competition summary |
| `docs/JOURNAL.md` | This journal |
| `data/` | The competition dataset, unmodified (769 MB). Never edit this. |
| `agents/` | Our agents. `first_agent.py` is the first. |
| `runs/` | One folder per experiment, numbered, holding its trace and video |
| `.venv/` | The Python environment |

### How to repeat it

**Environment.** We used `uv` (a fast Python package manager) with Python 3.12. The harness needs 3.11 or newer.

```bash
uv venv --python 3.12 .venv
```

```bash
uv pip install --python .venv/bin/python playwright==1.60.0 pillow kaggle
```

```bash
.venv/bin/playwright install chromium
```

**Dataset.** There is no Kaggle API token on this machine, so the zip was downloaded through the browser (Data tab, Download All, Download as zip) and unpacked into `data/`. The zip is 354 MB and expands to 769 MB. If you later create an API token at kaggle.com → Settings → API and save it to `~/.kaggle/kaggle.json`, this one command does the same thing:

```bash
.venv/bin/kaggle competitions download -c generalist-gaming-agent
```

**Run a game.** The harness must be started from inside `data/`, because that is where the `gga` package lives:

```bash
cd data && GGA_HEADLESS=1 GGA_TRACE_DIR=$PWD/../runs/001_first_agent_off_line/trace ../.venv/bin/python -m gga.game --game off_line --agent ../agents/first_agent.py --minutes 1 --video-dir ../runs/001_first_agent_off_line/video
```

- `GGA_HEADLESS=1` runs the browser without a visible window.
- `--game` takes an id from `data/games.json`.
- `--video-dir` saves a `.webm` recording you can open in Chrome to watch the run.
- `GGA_TRACE_DIR` is our own addition: it tells `first_agent.py` where to write its trace.

### Concepts

**What an "agent" is here.** A Python class with one method, `step(obs, tools)`, that receives what the game looks like right now and returns one action. Everything else (the model, memory, planning) is up to us and lives inside that class.

**How the harness plays a game.** It opens the game in a real Chromium browser, driven by Playwright (a browser automation library). It takes screenshots, hands them to our agent, and turns the agent's replies into real mouse and keyboard events.

**The clock.** The game runs at 20 frames per second. Every 4 frames (200 ms) there is a *grid point*, the only moments at which our actions can take effect. A reply lands on the first grid point after it arrives. To hit the very next grid point we must answer within about 130 ms; a model that thinks for 2 seconds misses 10 grid points, during which the game plays on without new input.

**Programs.** Every action becomes a small timed "program" of inputs. Three rules matter most:

- Any reply except `skip` *replaces* whatever program is still running.
- `skip` lets the running program continue. This is how a slow model keeps playing: send a long `sequence`, then reply `skip` while thinking.
- A program's last state stays held for up to 10 seconds, then everything is released.

**The four practice games** (from `data/games.json`):

| Game id | Genre | Goal | Human baseline |
|---|---|---|---|
| `off_line` | Racing | Stay on the green line; score is time on the line | 781 |
| `asteroid_capitalist` | Action | Fly and shoot rival ships; score is dollars earned | 5,760 |
| `blarglike` | Adventure | Turn-based dungeon; floor number × nutrients | 902 |
| `cavebots` | Strategy | Build defences; score is seconds survived | 600 |

Viewport sizes differ per game (640×640 for Off Line, 1600×1000 by default), so an agent must read `obs.info["width"]` and `["height"]` instead of assuming a size.

### Results of run 001

Our first agent presses Space, Enter and clicks the centre to start, then presses a random arrow key every turn.

| Measure | Value |
|---|---|
| Decisions in 60 s of game time | 299 |
| Frames seen | 1,196 |
| Action errors | 0 |
| Reply latency | 1.2 ms on average, 15 ms at worst |
| Grid points missed | 0 (every observation was exactly 4 frames after the last) |
| In-game score | 7 (human baseline 781) |

The harness itself printed `"score": null`. Local runs are unscored because the dataset does not include the score readers; we read the 7 off the game-over screen in the saved screenshots.

### What we learned

1. **The pipeline works end to end.** Environment, harness, agent, trace and video are all functioning.
2. **The agent died in under 5 seconds and then sat on the game-over screen for the remaining 55.** The screen says "press space to start", but our agent only presses Space once at the beginning. This is the "getting stuck" failure the competition description warns about, and it cost us over 90% of the run. Detecting a game-over or menu screen and restarting will matter in every game.
3. **A trivial agent is fast.** With no model, replies take about 1 ms and never miss a grid point. Latency will only become a problem once a large model is in the loop.
4. **Frame size hints at screen type.** The menu screenshot is about 41 KB as a JPEG while in-game frames are about 5 KB. A sudden change like that is a cheap signal that the screen changed, with no model needed.
5. **Local scoring is missing.** To measure progress locally we need our own way to read the score, by reading it off the screen or out of the game's page.

### Open questions for next time

- How do we score local runs? Options: read the score text from the screenshot, or look at how each practice game stores its score in the page.
- What does a run of each of the other three practice games look like with this same agent?
- What is the simplest rule that gets the agent off a game-over screen in any game?

---

## Entry 2 — 15 December 2026 — Scoring local runs, and all four practice games

### What we did

1. Worked out how the harness reads scores, and why local runs print `"score": null`.
2. Wrote our own score readers for three of the four practice games (`tools/local_readers.py`).
3. Wrote a run wrapper, `tools/play.py`, that plays a game with scoring and files everything in a numbered `runs/` folder.
4. Ran the first agent on every practice game.

### How to repeat it

One command now does a full scored run. Run it from the project root:

```bash
.venv/bin/python tools/play.py --game off_line --agent agents/first_agent.py --minutes 1
```

Options: `--game` is one of `off_line`, `asteroid_capitalist`, `blarglike`, `cavebots`; `--minutes` is game time (the real evaluation uses 10); `--name` labels the run folder; `--show` opens a visible browser window so you can watch live.

Each run creates `runs/<number>_<name>_<game>/` with `result.json` (scores), `trace/` (the agent's log and screenshots) and `video/` (a recording).

### Concepts

**Why local runs had no score.** The harness never reads the score from pixels. It reads the game's own variables. For each game there is a *reader*: a small patch applied to one of the game's JavaScript files as it is served to the browser, which adds a function reporting `{state, value}`. The harness polls that function every animation frame and remembers the best value. The organisers ship the machinery (`data/gga/state.py`) but withhold the readers themselves (`data/gga/readers/` is empty), because the full set would reveal the hidden games.

**How we filled the gap.** We read each practice game's source to find where it keeps its score, then wrote our own readers and registered them with the harness at start-up. Nothing in `data/` is edited.

| Game | Where the score lives | How we reach it |
|---|---|---|
| Off Line | A global `score` in `script.js`; the screen shows `floor(score / 10)` | Read it directly |
| Asteroid Capitalist | A private object inside a minified bundle: `var x={score:0};` | Rewrite that one statement to also expose the object |
| Blarglike | `global.gmlplayer_score` (a GameMaker export) | Read it directly |
| Cavebots | Inside compiled WebAssembly (written in Go) | Not reachable as a JavaScript variable; no reader yet |

**Hash pinning.** Each reader records the sha256 hash of the file it patches. If the file were ever different, the reader refuses to apply. A hash is a fingerprint of a file's exact contents; this guarantees a patch written for one version of a game is never applied to another.

**Normalisation.** `play.py` converts the raw score to the leaderboard's 0-to-1 scale with the harness's own formula and the human reference from `games.json`.

**Caveat.** These readers are our reconstruction, not the official ones. They should be close, but small differences from leaderboard scoring are possible. For example, we assume Asteroid Capitalist counts the best single run rather than the total across runs.

### Results: first agent, one minute per game

| Run | Game | Raw score | Human reference | Normalised | What happened |
|---|---|---|---|---|---|
| 002 | Off Line | 7 | 781 | 0.009 | Died in under 5 s, then sat on the game-over screen |
| 003 | Asteroid Capitalist | 0 | 5,760 | 0.000 | Never started: the Play button is not at the screen centre |
| 004 | Blarglike | 1 | 902 | 0.000 | Wandered until the battery ran out, then never pressed R to restart |

The scores were checked against the screenshots: Off Line's game-over screen shows "Score: 7" and Blarglike's status bar shows "Score: 1". Blarglike has a floor of 1 in `games.json`, so a raw score of 1 normalises to exactly 0.

### What we learned

1. **Every game failed for the same reason: the agent cannot see.** In Off Line it missed "press space to start"; in Asteroid Capitalist it missed the Play button (at about x=800, y=625, while we clicked the centre at y=500); in Blarglike it missed "Press 'R' to restart". The instructions were on screen or in the brief every time. Reading the screen and the brief is the first real capability the agent needs.
2. **Starting and restarting is a skill of its own.** A fixed opening routine (Space, Enter, centre click) worked for two of three games. Restarting after death worked for none.
3. **The brief already contains the answers.** `obs.info["controls"]` says "Click Play to start", "press R to play again", and so on. An agent that only parsed the brief would beat this one.
4. **Reading a game's source is a legitimate way to understand it,** and for the practice games it gives us exact scores. It will not work on the hidden games, so we use it for measurement only, never inside the agent.
5. **Cavebots is slow to run locally, and we have no result for it yet.** The harness advances the game one frame at a time and waits for each frame to finish, so game time and wall-clock time are separate things. The other three games run close to real time. Cavebots (a 14 MB WebAssembly build) does not: in one stretch it advanced about 6 game-seconds in a minute, and across the whole attempt it reached only 30 game-seconds before we stopped it. The Mac also went to sleep during the attempts, so we do not have a clean speed measurement. The partial trace is kept in `runs/005_first_agent_cavebots_INCOMPLETE/`. In the part that did run, the agent's centre click opened a settings screen instead of starting the game. Practical consequence: keep the Mac awake during runs, and use the three fast games for quick iteration.

### Open questions for next time

- Can the agent find and press the right start or restart control using only the brief text, before any vision model is involved?
- Which vision-language model can we run locally on this Mac for development, given the real runs will use Kaggle's 96 GB GPU?
- Can Cavebots be scored? Its score is seconds survived, which might be measurable from the game clock instead of from its internals.

---

## Entry 3 — 15 December 2026 — Agent 2 reads the brief

### What we did

1. Wrote `agents/brief_agent.py`, which uses the game's controls text to find the start, restart and movement keys. It has no AI model, and its moves are still random.
2. Gave it a way to notice a game-over screen: compare small greyscale copies of recent frames, and run the start routine again if the picture has stopped changing.
3. Wrote `tools/compare.sh`, which plays the three fast games with several seeds per agent and prints a table. Runs that already finished are skipped, so an interrupted comparison can be resumed by running it again.

### How to repeat it

```bash
tools/compare.sh cmp1 agents/first_agent.py agents/brief_agent.py
```

`cmp1` is only a label. Use a new one for each new experiment, because finished runs under the same label are skipped.

### Results: one minute per game, seeds 0, 1 and 2

| Game | Agent 1 raw scores | Agent 2 raw scores | Agent 1 mean (0-1) | Agent 2 mean (0-1) |
|---|---|---|---|---|
| Off Line | 7, 6, 3 | 14, 19, 25 | 0.007 | 0.025 |
| Asteroid Capitalist | 0, 0, 0 | 340, 420, 460 | 0.000 | 0.071 |
| Blarglike | 1, 2, 2 | 1, 2, 3 | 0.001 | 0.001 |

On Off Line and Asteroid Capitalist, agent 2's worst run beat agent 1's best. On Blarglike there is no meaningful difference. Cavebots was not tested.

These are one-minute games; the real evaluation plays ten minutes, so the numbers are not comparable with the leaderboard.

### Detecting a frozen screen took three attempts

| Version | Rule | What went wrong |
|---|---|---|
| 1 (runs 006-008) | Average change across the whole screen is tiny for 2 s | Fired 25 times in one minute of Blarglike. One small character moving barely shifts the average. |
| 2 (runs 009-011) | No single small area of the screen changes for 2 s | Never fired in Blarglike: creatures keep animating on the game-over screen. |
| 3 (current) | Version 2's rule, or the average stays tiny for 8 s | Restarts Blarglike after game over in all three seeds, but also fires several times during normal play. |

The false alarms did no visible harm in Blarglike, because pressing R mid-game did not restart it. In a hidden game where the restart key works at any time, they could throw away progress.

### Concepts

**Random seed.** The number that fixes a program's "random" choices. Running several seeds shows how much of a score is luck.

**Why one run is not enough.** With the same seed, version 1 scored 44 on Off Line and version 2 scored 14. We do not know how much of that gap came from the rule change and how much from luck, since a small change in timing sends a random player down a different path.

### What we learned

1. **Starting properly gave the biggest gain.** Asteroid Capitalist went from 0 in every run to 340 or more just by finding the Play button and firing.
2. **Restarting does not help if the play is poor.** Blarglike now restarts, but random moves collect almost nothing.
3. **Pixel change alone cannot say "game over".** The words "Press 'R' to restart" are on the screen, and reading them needs a vision model.

### Open questions for next time

- Which vision model is small enough to run on this Mac for development?
- How do we keep the agent acting while a slow model thinks?

---

## Entry 4 — 15 December 2026 — Mac or Kaggle? What other teams do

We checked the leaderboard, the Models and Code tabs, and several forum threads before choosing where to run a vision model.

### What we found

| Model (Models tab) | Best public score | Users |
|---|---|---|
| Qwen3.8-Flash-Next, compressed to 4-bit | 0.409 | 52 |
| Gemma 4 31B, compressed to 4-bit | 0.316 | 16 |
| Gemma 4 E4B (small) | 0.051 | 1 |
| Qwen2.5-VL 3B (small) | 0.007 | 1 |

- The leader is still at 0.588. The best public notebook lists 0.429, and it runs Qwen3.8-Flash-Next on Kaggle's GPU.
- The common design is a **fast actor** (quick replies, no long thinking) plus a **background coach** (the same model thinking slowly and updating the notes). Many also use hand-written solvers for the four practice games, which do not count in the final ranking.
- One participant says the RTX Pro 6000 shares the normal 30-hour weekly GPU quota. We have not confirmed this on our own account.

### Two findings that affect our plan

1. **Scores are noisier than the Data page says.** It says a resubmission typically moves 0.001 to 0.01. Teams resubmitting identical notebooks report about ±0.035. Copies of the 0.429 notebook scored 0.354 to 0.385. Compare averages of three or more submissions.
2. **Automatic restarting can hurt.** One team added a game-over detector with restart keys and fell from about 0.36 to 0.22, probably because of false alarms. Agent 2 uses the same idea and also has false alarms, so we should not carry it into a model-based agent without testing it.

### Decision

Develop and test code on the Mac; run the vision model on Kaggle. The small models that fit on this Mac have scored very poorly for others (only one user each, so weak evidence), and results from a small model would tell us little about a large one.

Sources: forum threads 763729, 765426, 766264 and 766295, and the notebook `ozertuu/gga-agent-0-429`.

---

## Entry 5 — 15-16 December 2026 — First vision-model run on Kaggle

### What we did

1. Copied the host's "GGA Starter: Gemma 4 31B on Transformers" into our Kaggle account as a **private** notebook.
2. Read the whole notebook before running it.
3. Changed one setting, `PLAY_SECONDS`, from 30 to 60, to match our one-minute local runs. The game is Asteroid Capitalist.
4. Started it with Save Version → Save & Run All. This runs the notebook once, saves the output and releases the GPU. It does not submit anything.

Session settings: RTX Pro 6000, internet off. The editor showed a GPU quota of 30 hours with this GPU selected, which supports what we read on the forum.

### How the starter agent works

| Step | What happens |
|---|---|
| See | Takes the current screenshot and shrinks it to fit in 768 x 768 pixels |
| Ask | Sends Gemma the rules, the screenshot, the game's brief and its own previous action |
| Answer | Gemma writes one action as JSON, for example `{"tool":"click","params":{"x":500,"y":500}}` |
| Convert | Gemma's coordinates run from 0 to 999, so the agent scales them to the game's real pixels |
| Act | Sends the action; if the reply cannot be read as JSON, it plays `skip` |

Useful tricks in it:

- **Prefilling.** The agent writes the first characters of the reply, `{"tool":"`, itself. Gemma has to continue from there, so it names an action immediately instead of chatting.
- **Prompt lookup.** It guesses upcoming words from text already in the prompt and lets Gemma check them all at once. The notebook says this makes replies about twice as fast.
- **Fixed reply time.** Every reply is sent at least 1.25 s after its screenshot, which makes runs repeatable.

Limits we can see from the code: it sees one still picture at a time, remembers only its last action, and has no plan or notes.

The run was still queued for a GPU after 20 minutes, so there is no Gemma result in this entry.

---

## Entry 6 — 16 December 2026 — Building agent 3 while the GPU is busy

### What we did

1. Wrote `agents/vision_agent.py`: the starter's agent plus one new ability, **memory**. It shows the model its last six actions and how much of the screen changed after each.
2. Tested it on the Mac with a stand-in model that returns canned replies, about a fifth of them deliberately broken. This tests everything around the model without a GPU.
3. Wrote `tools/build_kaggle_cells.py`, which packs the agent and our score readers into a Kaggle notebook (now `kaggle/agent3_notebook.ipynb`). On Kaggle it will play three games with memory off and on, and print real scores. We ran the same play cell on the Mac with the stand-in model. It has not run on Kaggle yet.

### A bug worth remembering

The first version told the model that pressing Space in Off Line "changed nothing", when Space had started the game.

A screenshot is drawn *before* the inputs that take effect at that moment. So the screenshot right after an action does not show its effect; the one after that does. We were crediting every change to the wrong action. After the fix, Space reads "21% of the screen changed", and the newest action reads "effect not visible yet".

We found this by reading the actual prompt, not the score. A wrong memory may be worse than none, and the score alone would not have told us why.

### Canned replies beat agent 2

| Game, one minute | Agent 2 (3 runs) | Stand-in (1 run) |
|---|---|---|
| Off Line | 14, 19, 25 | 82 |
| Asteroid Capitalist | 340, 420, 460 | 560 |

This is not intelligence. We wrote the stand-in knowing where the Play button is and that Space starts Off Line, and it is one run per game. The lesson: one-minute scores on these games are easy to raise by luck or by knowing the game, so a model beating agent 2 would not prove much. The stand-in is a tougher baseline.

### Next

1. Read the result of the queued Gemma run.
2. Run agent 3 on Kaggle, memory off against memory on.
3. Make a first real submission.

---

## Entry 7 — 16 December 2026 — A README people can watch

### What we did

- Put the project on GitHub in a private repo, without `data/` or `runs/`.
- Rewrote the README around real recordings, and moved the competition details to `docs/COMPETITION.md`.
- `tools/make_gif.py` turns our saved runs into side-by-side GIFs. `tools/make_diagrams.py` draws the animated diagrams.

### What we learned

- **Showing two agents side by side explains more than a score table.** You can see agent 1 stuck on the menu while agent 2 plays.
- **Two kinds of animation.** A GIF stores pictures, so it suits gameplay but gets big (ours are 1 to 2 MB). An animated SVG stores drawing instructions, so it stays tiny and sharp, but only suits diagrams.

---

## Entry 8 — 16 December 2026 — Queuing the memory test

### The question

Does showing Gemma its last six actions, and what each one changed, raise its score?

### The test

- Three games, three starting seeds each, once with memory off and once with memory on: 18 one-minute games.
- With memory off, the agent behaves like the host's starter. That makes it the baseline.
- Everything else stays the same, so a consistent difference should come from the memory.

### What we expect

We are writing this before seeing any result, so we can't fool ourselves later.

- Memory should help most when the agent is stuck, for example on a menu.
- It may not help in fast play. It describes what happened, not which way things are moving.
- Three seeds can show a big effect, not a small one. If the scores overlap, the answer is "we don't know yet".

### Setup notes

- `tools/build_kaggle_cells.py` now builds a complete notebook. The setup cell is the host's, unchanged, with credit.
- Importing the notebook carried over the data, the model and the internet setting, but **not the GPU**. Check the accelerator before every first run.
- Kaggle accepted a second GPU run while the first was still queued. The first had been waiting 40 minutes.

---

## Entry 9 — 16 December 2026 — Showing the agent what is moving

### The idea

One still picture can't show which way things move. Two pictures taken a moment apart can.

![Two screenshots 0.35 seconds apart, and the difference between them](media/motion.png)

The enemy ships appear twice in the difference picture, because they moved. The agent gets only the first two pictures. We made the third one to check that the pair is useful.

### What we did

- Added a `MOTION` switch to `agents/vision_agent.py`. It asks for a picture from 0.4 seconds ago and takes the closest one the game supplies, usually 0.35 seconds ago. The prompt tells the model the exact gap.
- The game already sends recent pictures with each turn, so we don't have to store any.
- The switch is off by default, so the memory test is not affected.
- Built `kaggle/motion_notebook.ipynb`: the same 18 games as the memory test, with motion off and on and memory off in both.

Tested on the Mac with the stand-in model only, which ignores the pictures. This shows that the right pictures are sent, not that they help.

### What we expect

- Motion should help most in Asteroid Capitalist, where everything moves. It should do little in Blarglike, which is turn-based.
- **The risk is speed.** Two pictures are more for the model to read. If a reply takes longer than 1.25 seconds, the agent acts later, which could cancel the benefit. The test prints reply times, so check those as well as the scores.

---

## Entry 10 — 16 December 2026 — A human plays Asteroid Capitalist

One of us played a full game: **$3,920** in roughly 3 to 6 minutes. That is 68% of the human baseline (5,760). Agent 2's best is 460, though in only one minute of play.

### How the human played

| Question | Answer |
|---|---|
| What killed you most? | Bullets |
| How did you play? | Kept moving, dodged bullets while shooting, and used the special powers when they appeared |
| How did you aim? | Held fire the whole time, since bullets are unlimited, and pointed at the targets |

### What the game's code says

- You have 8 lives, and one hit costs a life.
- There are two power-ups: a shield, which lasts 7.5 seconds, and double fire rate.
- A kill pays $10 times the enemy's health.
- The level is 6 minutes long, so a 10-minute competition game has time for another try.

### What this means for our agent

1. **Do two things at once.** The human moved and fired together. The agent can too, but only with the `sequence` action. A single click fires one shot.
2. **Dodging is the hard part.** The agent acts once every 1.25 seconds. We should watch whether it can dodge bullets at all at that speed.
3. **Power-ups need explaining.** The instructions we give the agent don't mention them. A player has to notice them and try.
4. **Keep the lesson general.** 28 of the 32 games are hidden, so "collect the gold icon" is no use to us. "Find out what new objects do, and remember it" is. That is a job for the coach.

This is one game by one person, so it is a source of ideas and not a measurement.

### Kaggle's limit on waiting runs

We tried to queue the motion test as a third run. Kaggle refused: "Maximum batch GPU session count of 2 reached." Runs that are still waiting count towards the two. The motion notebook is saved on Kaggle as a private draft, ready to start when a place opens. Since places are limited, each run should answer a question worth the wait.

---

## Entry 11 — 16 December 2026 — Research: how to get better, and what not to believe

Six researchers read public notebooks, community write-ups, about 25 papers, speed documentation, and the competition's own code. Two fact-checkers then tried to refute their claims, and a critic looked for gaps. Every score below was reported by its author unless marked as an estimate.

### What changed our mind

1. **Public scores flatter every agent.** The "0.429" notebook label conflicts with six sibling notebooks that give the same submission as 0.326. Copies of it read about 0.33 to 0.41.
2. **Sample-game scripts supply most of the public score.** A team that played only the hidden games scored 0.068, or about 0.09 per hidden game. The four scripted sample games are worth up to 0.25 of the public score and nothing for the private ranking, which decides the prizes. So a public 0.37 is roughly 0.15 on hidden games (estimate).
3. **Noise is smaller than we feared, but still big.** Pooled identical resubmissions give a standard deviation of about 0.018 per run. Three runs against three only reliably show a gain of about 0.04.
4. **Our hunch was partly right.** A fast player plus a slow background thinker is what the strongest public notebooks and several papers use. But nobody has shown how much the coach alone adds, and its parts were never tested one at a time.
5. **Faster replies did not raise scores by themselves.** Gemma with a start step scored 0.317 and Qwen's Flash-Next 0.318, one read each. A smaller, faster model scored worse (0.036 against 0.091).

### A bug found in our own agent

Our prompt says a `sequence` holds keys "until your next action". In the harness, click, move and press_key keep whatever the last sequence was holding. So the model believes it let go of a key when it didn't, and the prompt never shows what is really held. This text came from the host's starter, so it affects every agent built on it.

### What the critic told us to stop

- Adding features to agent 3 before choosing a base. Fix the held-key problem only.
- Judging ideas on three sample games for one minute. Our own canned replies beat agent 2 there.
- Comparing single submissions, or anything that includes the sample-game scripts.
- Pixel-based restart or menu alarms: one team's restart detector dropped them from about 0.36 to 0.22.
- Training a model. It cost about 3.5 GPU hours and made things slightly worse in a published test.
- Memory and motion as a verdict. Similar additions elsewhere were within noise. They remain good learning exercises.

### The plan, in order

| Step | What | Cost |
|---|---|---|
| 1 | Fix the held-key wording and add a reload guard on the Mac | no GPU |
| 2 | Read the queued Gemma run: median reply time and unreadable replies | already queued |
| 3 | Check that the public Qwen stack starts within 15 minutes and replies fast | about 2 GPU hours |
| 4 | Make one submission to learn whether scored runs use our weekly GPU quota | unknown |
| 5 | Compare it against Gemma with the sample-game scripts switched off | unknown |
| 6 | Audit at full length which games stay at zero and why | about 2.5 GPU hours |

### Ideas worth doing for a learning project

- Record when each game's best score was reached, to tell "too slow" from "wrong strategy".
- Play each practice game for 10 minutes ourselves and write down what we learned in the first minute.
- Pick the two final entries to fail on different games.
- Check whether each person's own Kaggle account has its own 30 GPU hours.

### Not found, so unknown

- Whether a scored run uses our quota.
- How the leader (0.588) does it. Nothing public explains it.
- The two notebooks "GGA Qwen Coach CA2" and "Qwen actor and background coach" could not be reached.

The research also warned against hunting for the likely hidden games. We won't.

---

## Entry 12 — 16 December 2026 — Fixing the held-key wording

### The problem

The starter's rules say a `sequence` holds keys "until your next action". The harness really keeps them held through a click, a move or a key press too, until a new `sequence` changes them. The model was never shown what was held, so it could believe it had let go of a key when it hadn't.

### The fix

A `HELD` switch in `agents/vision_agent.py`, on by default:

- The rules now say held keys and buttons stay down until a `sequence` changes them, and how to release everything.
- Each turn the prompt lists what is really down, read from `obs.held`: `Held down now: KeyW, left mouse button`.
- `GGA_HELD=0` brings back the starter's wording, so we can compare.

### Checks

- On the Mac with the stand-in model, the held line is right for held keys, a held mouse button, and nothing held.
- A full Off Line run scored the same with the switch on and off. That is expected, because the stand-in ignores the prompt, so it only shows that nothing broke.

### Note on what is queued on Kaggle

The memory test waiting on Kaggle was saved before this change, so it uses the earlier wording. When we read its result, remember that the held-key problem was still in it. The motion draft on Kaggle is also the earlier version. The notebooks in this repo have the fix.

---

## Entry 13 — 17 December 2026 — First real results with Gemma

Both GPU runs finished after waiting most of a day in the queue.

### Run 1: the host's starter, one minute of Asteroid Capitalist

43 turns. Gemma's median reply took 0.87 s and the slowest 1.26 s. Every screenshot came exactly 28 frames apart (1.4 s), and the game refused none of its actions. The notebook does not print a score.

### Run 2: memory off against memory on

Three games, three seeds each, one minute per game. Gemma 4 31B, with the earlier held-key wording.

| Game | Memory | Raw score per seed | Mean (0-1) | Median reply |
|---|---|---|---|---|
| Asteroid Capitalist | off | 670, 920, 610 | 0.127 | 0.87 s |
| Asteroid Capitalist | on | 710, 760, 670 | 0.124 | 0.87 s |
| Off Line | off | 93, 98, 93 | 0.121 | 0.65 s |
| Off Line | on | 67, 25, 25 | 0.050 | 0.37 s |
| Blarglike | off | 1, 1, 1 | 0.000 | 0.47 s |
| Blarglike | on | 2, 2, 2 | 0.001 | 0.54 s |

### What it means

- **Gemma beats everything we built before.** In one minute it scored 610 to 920 in Asteroid Capitalist (agent 2: 340 to 460) and 93 to 98 in Off Line (agent 2: 14 to 25). The human score for a full 10-minute game is 5,760 and 781.
- **Memory made Off Line clearly worse,** in all three seeds, and changed nothing elsewhere. This matches the research: similar additions by other teams were neutral or harmful.
- **Our prediction was wrong.** We expected memory to help when the agent is stuck. Instead it hurt in a game where the agent was not stuck.
- **A clue:** with memory on, Gemma's replies in Off Line were much shorter (median 0.37 s against 0.65 s). Something in the memory text changed what it chose to do. A likely suspect is our instruction "if an action changed nothing, do not repeat it". In Off Line, steering often changes little of the screen, so the agent may have been told to stop doing the right thing. This is a guess; we could not open the logs to check.
- **Blarglike stays at zero** with or without memory. Gemma never makes progress there.

### Decision

Memory stays off. Its switch remains so the code can be studied. The motion test is not worth a GPU place for now: the research gave similar ideas little support, and the next places should go to the plan in entry 11.

---

## Entry 14 — 16 December 2026 — Two runs queued: a speed test and our first entry

### 1. The Qwen speed test

The best public notebooks use **Qwen3.8-Flash-Next**, a much bigger model than Gemma: 125B parameters, but only 6B work on each word, so it can be fast. We copied the public notebook "GGA Agent 0.429+" (by ozertuu, built on the work of many others) as a private notebook, [`kaggle/qwen_timing_notebook.ipynb`](../kaggle/qwen_timing_notebook.ipynb) (kept out of git because it is someone else's code). We added one cell and changed nothing else. The cell answers three questions:

- **Does the model server start in time?** The competition allows 15 minutes from the notebook's start. The cell prints how many seconds it took.
- **How long does each decision take?** It plays one minute of Off Line and one of Asteroid Capitalist with the model, not with the scripted solvers that normally play the sample games. It prints the median, the slowest 5 % and the slowest decision.
- **What does the agent send?** It prints the first few commands.

Lesson: the public notebook listed every input but one, a notebook called "GGA SGLang Cache Builder" whose files cut startup time. We added it by hand. Always compare a copied notebook's inputs with the original's.

### 2. Our first competition entry

[`kaggle/submit_notebook.ipynb`](../kaggle/submit_notebook.ipynb), built by `tools/build_kaggle_cells.py submit`. It is the host's setup cell, our agent 3 (memory off, motion off, told which keys are held down), and the host's last cell, which hands the agent to the competition's server.

How a code competition entry works:

1. **Save & Run All** runs the notebook once. Here the server cell just writes a placeholder file and stops, so this is quick.
2. Then that saved version is **submitted**. Kaggle runs it again on its own machines, with the real server, and plays all 32 games, 10 minutes each.
3. The score appears on the leaderboard hours later. Public leaderboard: 16 games. Private leaderboard: the other 16.

What we expect: our agent plays the four sample games with Gemma, not with scripted solvers. The research found such solvers are worth up to 0.25 of the public score, so our entry will sit well below the top. That is fine. It is our own honest baseline, and it shows whether a scored run uses our 30 GPU hours.

---

## Entry 15 — 17 December 2026 — First submission, and the Qwen speed test results

Both runs waited about 2.5 hours in Kaggle's queue, then each ran in minutes.

### Our first submission

"GGA Agent 3 entry", version 1, submitted with the description "Agent 3 baseline: Gemma, memory off, held keys". Its own run took 61 seconds: Gemma loaded in 48 s, the log printed `memory 0 held 1 motion 0.0`, and the competition's server loaded our agent. Kaggle is now playing it on all games. The score will appear in a few hours.

One lesson from submitting: the notebook's Output page has a "Submit" button beside **every** file. Clicking it beside `agent.py` gives an error, because the competition reads `submission.parquet`. Select `submission.parquet` first.

### What the Qwen speed test measured

| Question | Answer |
|---|---|
| Does the model start within 15 minutes? | **Yes, at 672 s (11.2 min)**, leaving 3.8 min to spare |
| Where does startup time go? | 541 s just reading 185 GB of model files, 87 s unpacking the server |
| How often does it act in Off Line? | 148 decisions in 1 minute, median step 0.25 s, slowest 5 % 0.31 s |
| How often does it act in Asteroid Capitalist? | 117 decisions in 1 minute, median step 0.42 s, slowest 5 % 0.52 s |
| How often does the coach think? | 7 times in 2 minutes, about 16 s each |
| GPU time used | 14 minutes |

For comparison, our Gemma agent made **43 decisions a minute**, one every 1.4 seconds. The Qwen setup acts **about 3 times as often**. Two designs make that possible:

- **A fast actor.** It replies in about a quarter of a second, while a slow coach thinks for about 16 s in the background and passes on advice.
- **Short replies.** The actor answers with a tiny command such as `hold ArrowLeft 200`, not a full JSON action.

In Asteroid Capitalist the first commands were clicks stepping down the middle of the screen (`click 50%,20%`, then 26 %, 32 %...). This is the "start step", which probes for a menu button before the model takes over.

What the test did not measure: the score. Our cell timed the agent but did not read the game's score. Next time, a test cell should read the score too.

### What this means for us

The Qwen setup fits the rules, but with less than 4 minutes to spare at startup, and it acts 3 times as often as Gemma. The research found that speed alone did not raise scores, so the next question is whether it plays *better* on games it hasn't seen. Our submission's score gives us the Gemma side of that comparison.

---

## Entry 16 — 18 December 2026 — Our first score: 0.102

**Public score 0.102**, rank 2,257 of about 3,031 teams. The leader has 0.588, and 49th place has 0.428.

We had guessed 0.04 to 0.10 (best guess 0.07), so Gemma did a little better than expected. This is our baseline: Gemma with our agent 3, memory off, told which keys are held down, and no scripted solvers for the sample games.

### Two questions answered

1. **Do scored runs use our GPU hours? No.** Our quota read 0:41 of 30 hours after the scored run. That is exactly our own runs: 26 min earlier, 14 for the Qwen test, 1 for the entry. Playing all the games takes hours, and none of it counted. So submissions are free apart from the daily limit of 5. That makes a submission the cheapest full-length test we have.
2. **Where are we?** Around 0.10. Most teams between 0.40 and 0.59 use the scripted sample-game solvers, which the research found are worth up to 0.25 of the public score.

### What this changes

Submissions are free and play every game at full length, so we should use them to test ideas instead of spending GPU hours on our own one-minute tests. The catch is noise: a single submission varies by about ±0.02, so only a change of 0.04 or more is clearly real.

---

## Entry 17 — 20 December 2026 — Working in parallel: two entries queued, two research jobs

We stopped waiting for Kaggle's queue and split the work into four strands.

| Strand | Who | Status |
|---|---|---|
| Qwen without sample-game scripts (fair comparison with Gemma's 0.102) | Kaggle | queued, submits automatically once its run passes checks |
| Gemma + public sample-game scripts ("Path A") | Kaggle | queued, submits automatically |
| A "start step" that gets games off their menus | helper, on the Mac | running |
| Why Gemma scores zero in Blarglike | helper, research | done: [docs/research/blarglike_zero.md](research/blarglike_zero.md) |

### Two roads to a higher score

- **Path A: a better public score.** The top public notebooks play the four sample games with hand-written scripts that score nearly 1.0 each. That is worth about +0.2 on the public board and **nothing on the private board**, which only has hidden games and decides the ranking. We added the public scripts by huikang to our Gemma agent (`tools/build_kaggle_cells.py submit-solvers`). Expected: roughly 0.30. It tells us where our agent stands next to others who use the scripts.
- **Path B: really play unknown games better.** The best public agents score only about 0.10 to 0.15 on hidden games. This is where the real work is.

A safety detail: if a script fails to load, the dispatcher quietly hands that game to our agent, and the score would drop without any error. So the notebook now loads every script at start and prints `solver ok: <game>`. The automatic submit only goes ahead if all four lines appear in the log.

### What the Blarglike research found

- Blarglike is **turn-based**: one key press is one tile step. A step animates for a few frames, and presses during it are ignored. Doing nothing scores exactly 1. That is our "1, 1, 1".
- The score rises only when you collect a flower or take the stairs, so the model gets no feedback until then.
- The working public script does not send one move per look. It plans a route and sends **up to 8 moves at once**, each a one-frame press with a one-frame gap.
- Our agent sends **one move per 1.4 seconds**, about 43 a minute, while the goals are 10 to 25 tiles away.
- The robot and the stairs shrink to about 15 pixels in the picture Gemma sees.

**The most promising generic fix:** a new `moves` action. The model lists a few keys, such as right, right, up, and our code plays them quickly as separate presses. It should help any game where single taps matter: grids, puzzles, menus. It needs testing so it doesn't make the real-time games worse.

Several points are still guesses (marked [G] in the report), because we have never saved a real Gemma trace of Blarglike. Saving one costs about a minute of GPU.

### Rule for what comes next

**One change per submission.** Submissions are free and play every game for the full 10 minutes, but scores wobble by about ±0.02, so we change one thing at a time and only believe gains above about 0.04.

---

## Entry 18 — 20 December 2026 — A start step that gets games off their menus

The second helper built a **start step**: [`agents/start_step.py`](../agents/start_step.py), explained in [docs/research/start_step.md](research/start_step.md). It is off by default. `GGA_START=1` turns it on.

**The idea:** many games open on a menu ("press Space", "click PLAY"). A vision model can spend precious seconds, or the whole game, pressing the wrong thing. For the first 30 seconds, the start step tries cheap inputs without asking the model: Space, Enter, then clicks down the middle of the screen from the top. It watches a tiny grey copy of the screen, and once the game is clearly moving, it hands over to the model.

**On the Mac**, with the stand-in model, so this measures when each game started, not how well it was played:

| Game | Without | With start step |
|---|---|---|
| Off Line | first Space at 8.6 s | game running at 2.4 s |
| Asteroid Capitalist | PLAY hit by luck at 5.8 s | PLAY hit at 5.0 s |
| Blarglike | first Space at 8.6 s | game running at 1.6 s |
| Cavebots | **stuck in menus the whole minute** | PLAY hit at 3.0 s |

Three mistakes were found and fixed on the way, each a good lesson:

1. **The obvious click is not always right.** Clicking the screen centre hit SETTINGS in Cavebots, so the sweep now starts near the top.
2. **A quiet game looked like a menu,** so the step kept clicking inside a running game.
3. **An animated menu looked like a running game,** so no probes were played. A moving screen alone is no longer proof.

**Kept off:** a "rescue" that probes again when the screen freezes mid-game. With the stand-in it fired inside running games, and the research warned that one team's restart detector cost them 0.36 → 0.22.

**One safety fix:** the agent now works even if `start_step.py` is missing, and the notebook builder ships the file next to the agent.

**Next:** test it for real as one change per submission, `GGA_START=1` against our 0.102 baseline. Its gain, if any, should show on hidden games that stall on a title screen.

---

## Entry 19 — 20 December 2026 — Qwen without scripts: submitted

"GGA Qwen no solvers", version 1, was submitted with the description "Qwen stack (ozertuu v22), sample-game solvers off". Kaggle is now playing it on every game, and the score comes in a few hours.

Its own run took 425 s, half of last time's 848 s. Qwen was **ready at 407 s (6.8 min)**, against 672 s with the older cache notebook. The renamed cache notebook ("GGA 0.397+ SGLang Cache Builder") works with version 22 and starts much faster, leaving 8 minutes of margin before the 15-minute limit. The other likely reason for the speed-up is that the 185 GB of model files were read faster this time; Kaggle disks vary.

This entry and our Gemma baseline (0.102) play the same way: no scripts, every game played by the model. So the two scores compare **Qwen + coach** directly against **Gemma alone** on games they have no script for.

---

## Entry 20 — 20 December 2026 — Gemma + scripts: submitted

"GGA Agent 3 with solvers", version 1, was submitted with the description "Agent 3 (Gemma) + public sample-game solvers (huikang)". Its own run took 59 s. The log showed `memory 0 held 1 motion 0.0`, all four `solver ok:` lines, and the server loading our agent. The score comes in a few hours.

Two submissions are now waiting for scores:

| Entry | Sample games played by | Hidden games played by | Expected |
|---|---|---|---|
| Gemma baseline (done) | Gemma | Gemma | **0.102** |
| Qwen no solvers | Qwen + coach | Qwen + coach | about 0.10–0.20 |
| Gemma + solvers | scripts | Gemma | about 0.30 |

**How to read them together:** Gemma + solvers minus the Gemma baseline is roughly the value of the scripts on the public board. That number counts for nothing on the private board.

Lesson: the first click on Submit missed and nothing was submitted. Always check that the entry appears under My Submissions, and that the "submissions remaining today" count went down.

---

## Entry 21 — 20 December 2026 — A new limit: only 2 submissions scoring at once

The start-step entry ("GGA Agent 3 start step") finished its own run (63 s). Its log showed `start step 1 memory 0 held 1 motion 0.0` and the server loaded our agent. But Kaggle refused the submission: "Your team already has 2 pending submissions; please wait for one to finish scoring."

So Kaggle has **three** limits:

1. At most **2 GPU runs** queued or running.
2. At most **5 submissions a day**.
3. At most **2 submissions being scored** at a time. A scored run takes hours, so this one really sets the pace.

That makes each submission place worth more. Plan the next test while the current ones are scoring, so it is ready the moment a place frees up. The start-step entry is ready, and an automatic check submits it as soon as one of the two scoring entries finishes.

---

## Entry 22 — 20 December 2026 — Qwen without scripts: 0.148

| Entry | Who plays every game | Public score |
|---|---|---|
| Gemma baseline | Gemma, one action per 1.4 s | 0.102 |
| **Qwen, no scripts** | Qwen fast actor + slow coach, about 3 actions a second | **0.148** |

**Qwen is about 0.046 better**, just above the 0.04 we said a single comparison needs before we believe it. So the "fast player + slow coach" setup really does play unseen games better than our simple Gemma agent, but by less than the public notebooks' 0.33–0.41 suggests. Most of that gap came from the sample-game scripts.

My guess was 0.14 (range 0.10–0.20). It landed close.

**What it means for us:** Qwen's setup is the stronger base for the hidden games, which decide the ranking. But it is a large codebase written by others, and our own Gemma agent is the one we understand line by line. The next entries will show how much our own fixes (the start step, and later "several moves at once") add to Gemma. Then we decide whether to keep improving Gemma or move our fixes onto Qwen.

**Submitted now:** "GGA Agent 3 start step" (Gemma + start step on, no scripts), compared against the 0.102 baseline. Still scoring: "GGA Agent 3 with solvers". 3 submissions remain today.

---

## Entry 23 — 20 December 2026 — Gemma + sample-game scripts: 0.323

| Entry | Public score |
|---|---|
| Gemma baseline | 0.102 |
| Qwen, no scripts | 0.148 |
| **Gemma + sample-game scripts** | **0.323** |

The scripts add **0.221**, far more than any change to the agent itself. The public board averages 16 games, and the scripts only touch 4 of them. So on those 4 games they lifted the score by about 0.221 × 16 / 4 ≈ **0.88 each**, close to human level.

**Why we must not trust it:** the private board, which decides the final ranking, uses the other 16 games, and none of them is a sample game. There the scripts do nothing, and this entry plays exactly like the 0.102 baseline. The 0.323 helps our place on the public board, but it says nothing about how good the agent is.

**What it confirms:** our guess was about 0.30, and the "0.25 from scripts" we read in public notebooks matches what we saw. The real contest is the 12 hidden public games and the 16 private ones. On those, Qwen (0.148) leads Gemma (0.102) for now.

Still scoring: the start-step entry. If it beats 0.102 by more than 0.04, the start step helps on unseen games.

---

## Entry 24 — 20 December 2026 — Built: several moves in one reply

**The problem** (from `docs/research/blarglike_zero.md`): our agent makes one action every 1.4 s. In a game where one key press is one step, like Blarglike (a grid dungeon) or any menu, that is only about 43 steps a minute. The public Blarglike solver instead sends up to 8 key taps at once.

**What we built** (`agents/vision_agent.py`, switch `GGA_MOVES`, off by default):
- The model may now also reply `{"tool":"moves","params":{"keys":["ArrowRight","ArrowRight","ArrowUp"]}}`.
- Our code turns that into one timed `sequence`: each key is pressed for 2 frames, then released for 2 frames. That is 0.2 s per tap, so 6 taps take 1.2 s.
- While those taps are playing, the agent answers `skip` without asking the model, so its own plan isn't cut short.
- A longer list is cut to 6 keys rather than refused. An empty list or a wrong shape becomes a skip, as with any bad reply.

**Checked on the Mac** (stand-in model, Blarglike, 1 min, run 065):
- 14 move lists became key sequences, and the game accepted every one (0 action errors).
- The bad move replies (an empty list, a plain string, an unknown key) turned into skips without crashing.
- The agent waited correctly while its taps were playing.
- With the switch off, the rules text is byte-for-byte the same as before, and a `moves` reply is refused. So the baseline is untouched.

**Entry ready:** `kaggle/submit_moves_notebook.ipynb`, the baseline plus `GGA_MOVES=6` and nothing else, compared against 0.102. Builder mode: `submit-moves`.

**Lesson (a small bug of mine):** in the builder I put the new code after the line that adds the cell, so the change never reached the notebook. A check that printed the cell's switch lines caught it before upload. Always look at what was built, not at what you meant to build.

**What we expect:** a real gain on turn-based and menu-heavy hidden games. No change on fast action games, where the model shouldn't choose moves. The risk is that it wastes steps on bad plans.

---

## Entry 25 — 20 December 2026 — Reading the Qwen code: it already has our fixes

We read the Qwen notebook (our private copy of ozertuu's v22) to find where our start step and moves action would plug in. The answer: **they are already there**, and so is our next idea.

| Our idea | Qwen's version | Where |
|---|---|---|
| Start step (try Space/Enter/clicks on menus, no model) | The o1 start step. It plays start candidates while the opening screen still shows, for the first 15 s, and remembers which input got off a menu. Our `start_step.py` was a small copy of this idea. | `o1_agent.py`, and the `Agent` class in the cell after it |
| Several moves in one reply | The actor writes ONE LINE of commands, up to 12, e.g. `tap ArrowRight 3; tap ArrowUp`, where `tap` takes a count up to 20. Code turns the line into one timed `sequence`. | `parse_program`, `Compiler.sequence` |
| A readable screen (idea B) | It crops to the game area, enlarges small games up to 3×, sends 1024 px instead of our 768, and draws a faint 0–999 grid to help the model aim. | `QwenAgent._view` |
| Turn-based advice | A "MODE: live or turns" line from the coach, plus a tip for grid games: read the HUD, plan a route, never repeat a move that changed nothing. | `SYSTEM_PLAN`, `_TB_TIP` |

On top of that, Qwen has a **slow coach** (it writes SCREEN / SCORE / LEARNED / PLAN about every 16 s) and a **fast actor** (about 0.3 s per step).

**What this means:**
1. Moving our fixes onto Qwen would add nothing, because it has them all.
2. Our two Gemma tests now answer a different, useful question: **which of Qwen's features explain its 0.046 lead?** If the start step and moves bring Gemma close to 0.148, those features are the reason, not the model. If they don't, the lead comes from speed and the coach.
3. To beat Qwen on hidden games we need ideas Qwen does not have yet. Leads from earlier research:
   - better use of the coach's notes
   - learning from score changes within a game
   - not restarting when unsure (restart detectors hurt one team)

**Lesson:** read the strong baseline's code before building features. We built two things that a stronger entry already had. Still, building them in a small agent we understand made the Qwen code much quicker to read.

---

## Entry 26 — 20 December 2026 — Using the second GPU slot: Qwen + scripts queued

Kaggle lets us have 2 GPU runs queued at once, and only the moves run was in line. So we queued a second one: **"GGA Qwen with solvers v2"**. It is the Qwen stack (ozertuu v22) with the public sample-game scripts back on, unchanged otherwise. Expected public score: about 0.35–0.43. It is our first try at the 0.40 public mark.

**Lesson (inputs get lost on import):** a notebook file (.ipynb) only remembers the inputs listed in its metadata. Kaggle's "Import Notebook" dropped them all, including the "GGA 0.397+ SGLang Cache Builder" notebook, which was never in the metadata. The fix that worked:
1. open our working "GGA Qwen no solvers" notebook and use **Copy & edit**, which keeps every input;
2. import the new .ipynb into that copy;
3. add the cache-builder notebook back by hand (Add Input → Notebooks), then set the GPU.

The first attempt left an unused notebook, "GGA Qwen with solvers", with no inputs. It was never run.

---

## Entry 27 — 20 December 2026 — Moves entry submitted

"GGA Agent 3 moves" waited about 4 hours for a GPU, then ran in 76 s. Its log showed `moves 6 start step 0 memory 0 held 1 motion 0.0`, the server loaded our agent, and there were no errors. It is submitted and scoring.

It is the 0.102 Gemma baseline with one change: the model may reply with up to 6 key taps at once. If it scores above about 0.14, the moves action really helps on unseen games. The score should come in about 6–7 hours.

Now 2 entries are scoring (start step and moves), so Kaggle's limit of 2 is reached. "GGA Qwen with solvers v2" is still queued for a GPU, and its auto-submit check will wait for a free place.

---

## Entry 28 — 20 December 2026 — Start step: 0.108 (no real change); Qwen + scripts submitted

| Entry | Public score |
|---|---|
| Gemma baseline | 0.102 |
| **Gemma + start step** | **0.108** |
| Qwen, no scripts | 0.148 |

**The start step did not really help.** +0.006 is well inside the noise (runs of the same agent differ by about 0.018), and far below the 0.04 we said a real gain needs. On the Mac it got games running 2–7 s sooner, but in a 10-minute game a few seconds hardly matter. Gemma itself was already getting past most menus by reading the screen.

**What it tells us about Qwen's lead:** Qwen's start step is fancier than ours, but ours was enough to show that getting started is not where the points are. So Qwen's 0.046 lead most likely comes from playing better once the game runs: its speed, the coach, several moves per reply, the sharper screen. The moves entry, still scoring, tests one of those.

**Lesson:** a fix can work perfectly (games started sooner) and still not move the score, because it fixed a small part of the problem. Ask "how many points could this possibly win?" before building it.

**Submitted:** "GGA Qwen with solvers v2" (Qwen + the public sample-game scripts, unchanged). Its run was ready at 574 s and loaded the agent. Expected public score about 0.35–0.43, against 0.148 without scripts. That was the last of today's 5 submissions.

---

## Entry 29 — 21 December 2026 — Moves: 0.086 (no gain, maybe slightly worse)

| Entry (each is one change on the Gemma baseline) | Public score | Change |
|---|---|---|
| Gemma baseline | 0.102 | — |
| + start step | 0.108 | +0.006 |
| + moves (up to 6 taps per reply) | **0.086** | **−0.016** |
| Qwen, no scripts (for comparison) | 0.148 | +0.046 |

**The moves action did not help.** −0.016 is inside the noise (about 0.018), so the honest reading is "no change, possibly a little worse". It is certainly not the +0.04 we hoped for.

**Likely reasons (guesses, not checked, since we cannot see the hidden games):**
- Gemma may use `moves` where it hurts. In real-time games, a burst of 6 taps followed by about 1.2 s of waiting is worse than one well-timed input.
- In turn-based games, a 6-step plan made from one blurry 768 px screenshot often walks into walls. More moves from a bad plan are not better.
- Fewer model calls per minute means fewer chances to notice a mistake.

**What it tells us about Qwen's lead:** neither feature on its own moves Gemma toward 0.148. Qwen's lead is not "start step + several moves". It comes from the whole package working together: a faster model (about 0.3 s per step against 1.4 s), the coach that writes a plan every ~16 s, the sharper screen, and a "live or turns" mode that decides **when** to use multi-moves.

**Decision:** stop adding features to Gemma agent 3. Our two careful one-change tests have shown the simple agent is not where the points are. Build on Qwen from now on, and test ideas Qwen does not already have.

**Lesson:** a one-change test that says "no" is still worth its submission. It saved us from stacking more features on the wrong base.

---

## Entry 30 — 21 December 2026 — Qwen + scripts: 0.351, our best public score

| Entry | Public score |
|---|---|
| Gemma baseline | 0.102 |
| Gemma + start step | 0.108 |
| Gemma + moves | 0.086 |
| Qwen, no scripts | 0.148 |
| Gemma + sample-game scripts | 0.323 |
| **Qwen + sample-game scripts** | **0.351** |

**What the scripts add:** 0.351 − 0.148 = **0.203** for Qwen, about the same as the 0.221 they added to Gemma. As expected, the scripts lift the 4 sample games almost to human level, whoever plays the rest.

**Why it's below the notebook's "0.429":** the public notebook's title number came from a different version and from its author's own runs, and one run varies by about 0.02. Our copy is version 22 unchanged, so 0.351 is a fair measure of it today. Lesson: a notebook's title score is a claim, not a promise.

**What really counts:** the private board has no sample games. There, Qwen + scripts should play like Qwen without scripts (0.148 on the public board) and Gemma + scripts like Gemma (about 0.10). So of our entries, **the two Qwen ones are our best bets for the final ranking**, and 0.351 is our best public number.

**Summary of this round (5 submissions, about 20 hours):**
1. Qwen beats Gemma on unseen games by about 0.05.
2. Our start step and moves don't help Gemma. Qwen's lead comes from the whole package, not from those two features.
3. The sample-game scripts add about 0.2 on the public board and nothing on the private one.
4. Next: build on Qwen, testing ideas Qwen does not have yet, one change per submission.

**Leaderboard check (21 December):** with 0.351 we are **rank 1326** on the public board (up from 2257 with 0.102). For scale, #1 is 0.588, #10 is 0.468, and #49 is 0.433. Many teams sit at about 0.43–0.44, probably public notebooks run as-is. At 0.351 we share our place with dozens of teams on the same score, so small gains move us a long way.

---

## Entry 31 — 21 December 2026 — Three research agents, and the final plan

We ran three agents at the same time, all read-only: one ranked the public notebooks, one read the forum, one reviewed the Qwen code.

### What the notebook scout found
- **No public notebook is a real upgrade.** All top notebooks (0.40–0.43) run the same Qwen3.8-Flash-Next stack with the same inputs. Their "best score" badges are the best of many versions and runs.
- The most honest one (goodpjw2008, "Many Versions, No Clear Gain") made 63 submissions across 18 versions: **mean 0.360**, best 0.414, SD 0.019, and no version clearly better (p = 0.79).
- So the crowd at 0.43 is mostly **luck from resubmitting**, because the leaderboard keeps each team's best run. Our 0.351 is right at the honest average.

### What the forum researcher found
- **The noise is bigger than we thought:** identical code has scored 0.319 and 0.389. Compare the **mean of 3+ runs**, never one run.
- **What hurt, measured on the leaderboard by one team:**
  - reflexes that override the model mid-game (0.305 vs 0.36)
  - a game-over detector + restart (0.22 vs 0.36)
  - changing several things at once
- **What helped, with weaker evidence:**
  - Planto (17th): a supervisor that watches the score, nudges only after 60 s of a flat score, and keeps the best controller. Paired local runs went from 0.139 to 0.171–0.191.
  - Don't let the coach's thinking budget fall below about 1200–2400 tokens: generated code gets cut off (0.374).
- **The harness matters more than the model:** the same 125B model scored 0.098 in one person's simple agent and about 0.39 in the public stack. That matches our Gemma results.
- **Rules:**
  - Every submission plays all 32 games (confirmed by a host).
  - A straight copy of a public notebook **cannot win a prize** (Rule C.14a), so our own changes matter.
  - The team-merger deadline is 22 February.
  - The top 5 teams have shared nothing.

### What the code reviewer found (Qwen v22)
- **The agent never measures the score.** The coach writes a free-text `SCORE:` line, but nothing turns it into a number, compares it over time, or links it to the tactic that caused it.
- Actions are judged by how much the screen changed, which a death animation also does.
- No memory between lives. The fast actor never sees the score.
- It ignores `obs.program_left_s`.

### The final plan

**Rule 1, how we test:** one change at a time, measured as the **mean of at least 2–3 runs**, compared against a baseline that is also re-run. With 5 submissions a day and at most 2 scoring at once, that means about 4 test runs a day. Before spending submissions, screen ideas cheaply on Kaggle's GPU with paired short runs on the sample games, scripts off.

**Rule 2, what we change:** only ideas aimed at unseen games, and never an override that takes control from the model. No restart detectors, no reflexes.

**Phase A (now):** build a **score tracker** into the Qwen agent.
1. Read the coach's SCORE as a number and keep its history.
2. Tell the coach "score now X, 10 s ago Y, best Z", and which of its past plans raised the score.
3. Give the actor the same line plus the tactic that worked best.

It only adds information; it never takes control. This is the gap the code review found, and it is closest to what helped Planto.

**Phase B:** cheap settings, one at a time:
- the coach every 10 s instead of 15 s
- coach advice treated as stale after 30 s instead of 75 s
- **not** a smaller thinking budget, which the forum says hurts

**Phase C:** a life log, so the coach remembers "life 1 reached X, died because…". No restarting.

**Final pick:** the 2 entries with the best **mean** on the public board, with scripts on (they don't hurt the private board). We will not chase single lucky runs.

---

## Entry 32 — 21 December 2026 — Phase A built: the score tracker

**The gap:** the Qwen agent's coach writes `SCORE: …` every ~15 s, but the code only echoes the text back. Nothing tells the coach or the fast player whether the score is rising, or which plan raised it. The agent judges its actions by how much the screen changes, and a death animation changes it too.

**What we built:**
- `agents/score_tracker.py` (our code). It reads the SCORE line as a number: `$3,920` → 3920, `Level 3, Score: 450` → 450, `1.2k coins` → 1200, `?` → nothing. It keeps the history and closes each plan's "account" when the next reading arrives.
- **The coach now sees:**
  ```
  Score: now 120 (read 18 s ago), +0 since your reading before that, best this game 120.
  Your recent PLANs ... with how the score changed while each one ran:
    [+120] press Space to start, then jump over gaps
    [+0] collect coins on the top row
  ```
- **The player now sees** the same trend plus "the tactic that raised it most (+120): …".
- At the end of each game, the log prints e.g. `4 readings, last 120, best 120, 1/3 plans raised it`, so we can see whether the coach reads scores at all.
- `tools/patch_qwen_score.py` adds the tracker to our private Qwen notebook (6 small insertions, each checked to match exactly once) and writes `kaggle/qwen_score_notebook.ipynb`. The Qwen notebook is other people's code and stays out of git. Our change is the script.
- Switch: `GGA_SCORE=0` gives the unchanged agent.

**Safety, following the forum's lessons:** it only **adds lines to prompts**. It never presses a key, restarts, or overrides the model.

**Checked on the Mac:**
- 12 realistic SCORE lines all parse correctly.
- The prompt lines look right.
- With no score yet, nothing is added.
- Every cell of the patched notebook parses.
- The full agent cannot run on the Mac (it needs the GPU and SGLang), so its first real run is on Kaggle.

**How we'll judge it (Rule 1):** it's one change against Qwen + scripts. The baseline is 0.351 from one run, and the public mean of this stack is about 0.36. Runs vary by ±0.035, so the tracker needs **2–3 submissions** and its mean must beat the baseline mean by about 0.04 to count.

---

## Entry 33 — 21 December 2026 — Phase B built: the coach every 10 s

**Why now:** Kaggle lets 2 GPU runs wait in the queue at once. The score tracker needs only one, because both of its submissions use the same output file, so the second slot was free.

**The change (one only):** the background coach plans every **10 s instead of 15 s** (`PLAN_EVERY_S`). It's built on plain Qwen + scripts, **not** on the tracker, so each change is compared against the same baseline. Script: `tools/patch_qwen_cadence.py`. The notebook copy is gitignored.

**What we left alone, and why:** we planned to also cut `COACH_STALE_S` (how old a coach reply can be before it's thrown away) from 75 s to 30 s. But if a coach reply takes longer than 30 s, it would be thrown away completely, and we don't know how long replies take yet. The tracker run's log prints the coach's timing, so we decide after reading it. This also keeps Phase B to one change.

**Kaggle notes:**
- The first import into the copy dropped 4 inputs (competition, dataset, 2 models) instead of the usual 1. Importing again brought them back, and then we re-added the cache builder. All 5 were checked before saving.
- After a reload, the editor's contents list showed only 11 of 16 sections. Scrolling down loaded the rest (16 of 16). It was lazy loading, not a cut-off file.

**Status:** "GGA Qwen coach 10s" v1 and "GGA Qwen score tracker" v1 are both queued for the GPU. The coach-10s entry **won't be submitted yet**: the tracker's 2 runs will fill both scoring slots for about 7 hours, and this one goes in after they finish.

---

## Entry 34 — 22 December 2026 — Score tracker submitted twice

- After about 4 h in the GPU queue, "GGA Qwen score tracker" v1 ran in 552 s with no errors.
- The log showed `score tracker on: True`, `serving at 534s, model=ready` and `Loaded agent: Agent`, with no Traceback. The model needed 534 s of the 15-minute startup limit.
- **Submitted twice** from the same output file: "run 1 of 2" and "run 2 of 2". Kaggle replays all 32 games fresh for each, so they are two independent measurements. Both show "Notebook Running".
- **How we'll judge it:** the average of the two scores vs our 0.351 baseline (one run; the public average for this stack is about 0.36). It needs about **+0.04** to count as real. Scores arrive in about 6–7 hours.
- Kaggle quirk: the Submit dialog on the notebook's Output page closed by itself a few seconds after opening, twice. The fix was to open it, type the description and check it in one quick sequence, then click Submit. Both entries were confirmed on My Submissions.
- Next: when these 2 finish, the scoring slots free up for "GGA Qwen coach 10s" (Phase B), which is still in the GPU queue.

---

## Entry 35 — 23 December 2026 — Score tracker: no measurable gain

| Entry | Run 1 | Run 2 | Mean |
|---|---|---|---|
| Qwen + scripts (baseline) | 0.351 | — | 0.351 |
| Qwen + scripts + **score tracker** | 0.338 | 0.365 | **0.352** |

- The difference is **+0.001**, far below the +0.04 we said a real gain needs. The two tracker runs alone differ by 0.027, which shows how big the noise is.
- **Verdict:** the score tracker doesn't help in a way we can measure, and it doesn't hurt either. Giving the model more information through prompts is not enough on its own. That matches the forum: the harness matters more than the prompt text.
- The coach-10s run (Phase B) finished on Kaggle with no errors. On that machine the model took 812 s to load instead of 534 s; load time varies between machines (the forum saw 554–937 s). It is ready to submit now that both scoring slots are free.

---

## Entry 36 — 23 December 2026 — Second swarm: Phase C built, and the hard truth about small changes

Two agents ran in parallel: a builder and a researcher.

**Builder, Phase C "life log" (built and pushed, not run):**
- `agents/life_log.py` and `tools/patch_qwen_lifelog.py`.
- Each time the screen changes completely (death / new level), it keeps one line with the coach's score and what it had learned. Up to 6 per game, shown to the coach.
- It only adds prompt text. I checked it myself: all 21 cells parse, and the save step sits inside the existing "screen changed completely" branch.

**Researcher (other authors' claims unless marked verified):**
- **Verified:** ozertuu's v23 is the same code as our v22 (Kaggle shows "+0 −0"). His newest agent lives in his "SGLang Cache Builder" notebook (v52, best 0.414, a single run): longer coach memory and 8 small fixes switched on.
- goodpjw2008, now 68 submissions: **mean 0.362, SD 0.019, no version clearly better.**
  - He already tested a faster coach: every 8 s gave 0.369 and 0.359; every 5 s gave 0.360. So **our coach-10s test will most likely show nothing.**
  - A score nudge gave 0.363, about the same as our tracker.
- His most promising idea is "**looks**": the coach boxes objects once, the code learns what they look like, and controllers find them by appearance instead of colour.
  - It found the player in 147 of 158 test frames, vs 56 by colour.
  - On the leaderboard it scored 0.385 and 0.379 (2 runs), vs 0.366 for his base.
  - The gain disappeared on his local test games once he added more baseline runs.
- Planto's "supervisor" is a stall report sent to the coach, not an automatic rollback. A rebuild without it averaged 0.347.
- **Bottom line:** no verified single change gives +0.04. Realistic gains from tweaks are +0.00 to +0.02, which take many runs to tell apart from noise.

**What this teaches us:** the public Qwen stack sits on a plateau around 0.36. Prompt text, timing and bookkeeping changes (our tracker, a faster coach, a score nudge) all land inside the noise. A real step up probably needs a different *capability*, for example better object finding ("looks"). The top 5 teams (0.48–0.59) have shared nothing.

---

## Entry 37 — 23 December 2026 — Testing "looks" (goodpjw v27)

- **What:** an unchanged copy of goodpjw2008's notebook, **version 27**. That's his "B2" base (ozertuu v21 plus 6 small fixes) with **B19 "looks"** added.
  - The coach boxes objects once ("OBJECTS: player x1 y1 x2 y2; enemy …").
  - The code learns what each object looks like (its colours and pattern, also mirrored and turned).
  - The coach's controllers find them again with `s.see('player')` and `s.all('enemy')`.
  - In his test it found the player in 147 of 158 frames, vs 56 by colour.
- **Why this and not more prompt tweaks:** our tracker and other people's faster-coach and score-nudge tests all came out flat. Looks is a new *ability*: the controllers can actually see.
- **How:** we opened version 27 and used "Copy & Edit This Version". That keeps all 5 inputs, so there was no import and no lost cache input. The notebook is "GGA looks test (goodpjw v27)", RTX Pro 6000. Its first cell said "New in this version… by their looks", which confirms the code is version 27. This time it started running with no queue.
- **Note:** this is a straight copy of someone else's public notebook, so it can't win a prize (Rule C.14a). Here it is a measurement: if looks helps, we build on it with our own changes.
- **Plan:** submit it twice (run 1 and run 2) once the run finishes. Compare the mean with our 0.351 baseline and 0.352 tracker. It needs about +0.04 to count.

---

## Entry 38 — 23 December 2026 — Looks: run 1 scored 0.374, run 2 submitted

- The daily limit split the two runs. Run 1 went in at about 00:20 on 23 Dec, when Kaggle showed only 1 submission left. Run 2 went in after the reset.
- **Run 1: 0.374.** That's above anything we had: baseline 0.351, tracker mean 0.352, best single run 0.365. But one run proves nothing, since the same code has ranged 0.338–0.388 for this author. Run 2 is "Notebook Running".
- **How we'll judge it:** mean of run 1 and run 2 vs 0.351 / 0.352. It needs about +0.04, so a mean of about 0.39 or more. The author's own two looks runs were 0.385 and 0.379.
- Kaggle quirk: the browser stalled while clicking Submit for run 2, so it wasn't clear whether it went through. My Submissions showed exactly one run-2 entry, so we didn't submit again. **Always check before retrying a submit.**

---

## Entry 39 — 25 December 2026 — Looks result: 0.373 mean, our best

| Entry | Runs | Mean |
|---|---|---|
| Qwen + scripts (ozertuu v22) | 0.351 | 0.351 |
| + score tracker | 0.338, 0.365 | 0.352 |
| **looks (goodpjw v27)** | **0.374, 0.372** | **0.373** |

- Looks is **+0.021** above our baseline. Both of its runs beat every run we've had before, and they sit close together (0.002 apart).
- **Is it real?** Not proven by our own +0.04 rule. With runs varying by about ±0.02, two runs against three can't prove a gain of 0.02. But all the evidence points the same way:
  - the author's own two looks runs: 0.385 and 0.379
  - his base without looks ("B2"): 0.366 over 25 runs
  - Our honest read: looks is probably a **small real gain, about +0.01 to +0.02**. Part of our +0.021 comes from his B2 fixes, not from looks itself.
- Public best is now 0.374.
- **Decision:** make goodpjw v27 (B2 + looks) our new base. It has the best measured mean, and it adds a real ability: controllers can find objects by how they look. Since a plain copy can't win a prize, our own changes go on top of it from now on.

---

## Entry 40 — 25 December 2026 — Third swarm: studying the looks code

We downloaded our copy of goodpjw v27 (`kaggle/looks_v27_notebook.ipynb`, gitignored, someone else's code). Three agents read it in parallel.

### How looks works (agent 1)
- The coach adds a line like `OBJECTS: player 590 640 650 700; enemy …`.
- The code learns each object's colours and pixel pattern (plus mirrored and rotated copies), then finds it again with a colour scan followed by a pattern check, preferring spots near where it was last seen.
- **Only coach-written controllers use it.** The fast actor never gets told where things are.
- **Bug, confirmed by running the parser myself:** `enemy1 300 180 340 230` is read as "enemy" at the wrong place (90,320, size 179×40). The digit in the name gets taken as the first coordinate. `enemy_2 …` and `coin2: …` work.
- Smaller issues:
  - re-boxing an object doesn't refresh its age, so the player can be dropped first;
  - an object that changes how it looks isn't relearned while the tracker still "sees" it;
  - old looks survive into a new level.

### What actually differs from our old base (agent 2)
- Coach timing, thinking budget, memory and solvers are **the same**. The differences are 6 small fixes plus looks:
  - fewer wasted start-up probes per menu
  - an earlier frame shown when stuck
  - 3 lessons kept after a game over
  - restarting a controller after a flash
  - reading bold field names
  - controllers allowed to stay quiet for 15 s
- The author scored none of them on its own. Our +0.02 is **probably mostly luck**, with maybe +0.01 real. The likeliest source is the start-up probe limit.
- **Weak spot, confirmed in the code:** when the screen changes completely (pressing Play on a title screen), the actions in the coach reply already on its way are thrown away. A new request is only sent straight away if 6 s have passed since the last one; otherwise it waits for the 15 s cycle. So **the coach can miss the start of play by up to ~15 s, in every game with a title screen.**
- Also: a controller stops after about 1.6 s of still screen and doesn't come back on its own. Turn mode only works for mouse games.

### Offline testing (agent 3)
- The looks code **runs on its own** without the model or Kaggle. It needs numpy and OpenCV, which our `.venv` doesn't have yet. For a quick smoke test the agent borrowed another local Python environment, without installing anything.
- We already have frames: about 700 screenshots and 65 videos of the 4 sample games in `runs/`.
- Smoke test: looks followed the Blarglike player correctly. It **lost the Off Line player** once its two-colour health bar changed colour.
- Automatic true positions are easy for Off Line (a JavaScript variable) and likely for Asteroid. Worth building as a small benchmark: it measures tracking, not score.

### What we take from it
- With per-run noise of ±0.02, the leaderboard can't confirm gains of +0.01. We need changes that are **clearly right by logic**, small, and safe, and we accept that we can't prove each one.
- Candidate first change of our own: **re-plan as soon as a scene change makes the in-flight coach reply stale.** It's a few lines, takes no control from the model, and helps the first seconds of every new game and level. Optionally bundled with the OBJECTS-name parser fix.

---

## Entry 41 — 25 December 2026 — Our first fixes on the looks base ("ours1")

Script: `tools/patch_looks_ours1.py`. It reads `kaggle/looks_v27_notebook.ipynb` and writes `kaggle/looks_ours1_notebook.ipynb`; both notebooks are gitignored. There are 7 small insertions marked `ADDED BY US`, each checked to match exactly once. Two switches turn our changes off for comparison.

**1. Fast re-plan after a scene change (`GGA_REPLAN`, on).**
- When the screen changes completely, we remember it. The coach is asked again as soon as the usual 6 s minimum gap allows and no request is in flight.
- Before, if the change came less than 6 s after a request, nothing happened until the 15 s cycle.
- No new kind of action and no higher rate than before.
- A counter `replan` is added to the agent's stats line.
- **Simulation**, using the real condition taken from the patched code: Play pressed 1 s after a coach request. The next request now comes **5 s** after Play instead of **14 s**. When Play comes 6 s or more after the last request, both versions already asked straight away.

**2. OBJECTS name fix (`GGA_OBJFIX`, on).**
- Names may now end in digits, and an index before the box is understood.
- Tested on 11 forms. All 8 that already worked give **identical** results. These are fixed:
  - `enemy1 …; enemy2 …`: before, one wrong "enemy" box; now `enemy1` and `enemy2` at the right places
  - `enemy 1 …; enemy 2 …`: now `enemy_1` and `enemy_2`
  - `blue-ghost: …`: before read as "ghost"

**Checks:** all 21 code cells of the new notebook parse. The full agent can't run on the Mac (it needs the GPU and model server), so its first real run is on Kaggle.

**How to judge it:** the expected gain is small (about +0.01), and 2 leaderboard runs can't prove that. We'll accept it if its mean isn't worse than looks (0.373) and nothing breaks. The scored runs' logs are hidden from us, so the new `replan` counter can't be read there.

---

## Entry 42 — 25 December 2026 — "looks + ours1" on Kaggle, run 1 submitted

- Built from a copy of our looks notebook, with `kaggle/looks_ours1_notebook.ipynb` imported. The first import dropped **all 5** inputs. Importing a second time brought all 5 back, this time including the cache builder, because this notebook's file lists it.
- Log: `ours1: replan True | objects-name fix True` and `Loaded agent: Agent`, no errors. Kaggle shows +33 / −4 lines against the looks base, which is exactly our patch.
- **Run 1 submitted** on 25 Dec, ~12:35.
- **Daily limit:** Kaggle again showed only **1 submission left today**, as on 23 Dec. In practice we're getting **1 submission per day** now, not 5. We don't know why: the rules may have changed, or it may be how Kaggle counts. Run 2 is scheduled for just after the reset (~05:47 on 26 Dec).
- **Lesson for planning:** with 1 submission a day, each 2-run test takes 2 days. Pick tests carefully, and put more effort into offline checks.

---

## Entry 43 — 25 December 2026 — First Mac test of the looks tracker (free, no Kaggle)

**Why:** we only get 1 submission a day now, so ideas should be checked on the Mac before we spend a submission on them.

**What we built** (`tools/looks_test/`):
- `record_offline.py` plays **Off Line** in a headless browser with random arrow keys. Every 0.2 s (the controllers' 5 Hz) it **pauses the game**, saves a picture, and reads the player's **true box from the game's own JavaScript** (`player.x`, `player.y`, …). This gives exact labels for free.
- `eval_looks.py` gives the tracker a coach box at the start, then checks every frame: did it find the player, and how far off was it? (The player is about 62 units wide on the 0–999 grid; "on target" means within half of that.) It runs three cases: exact box once; a rough box once (off by up to ±20 and 0.8–1.4× size, like a real coach); and a rough box every 15 s.
- The v27 looks code (goodpjw's) is extracted next to the scripts but kept **out of git**.

**Result with the unchanged v27 tracker** (2 recordings, 150 frames each):

| Case | Recording 1 | Recording 2 |
|---|---|---|
| Exact box, once: on target | 27% | 21% |
| Rough box, once: on target | 18% | 14% |
| Rough box every 15 s: on target | 36% | 46% |

**Why so low.** We found two causes:
1. **Colour change.** When Off Line's player takes damage it **flashes purple** instead of blue. The tracker scores colour first and drops anything below the bar before it ever checks the shape. The shape still matched well (0.86 out of 1), but it was never consulted. So the player was lost on almost every frame where it was hurt.
2. **Rough boxes are refused.** If the coach's box is off by about a quarter of the object, part of the object falls in the ring the tracker uses as "background". The object then doesn't "stand out", and the box is refused as `empty` (2 of 5 tries).

**Prototype fix** (`looks_fix.py`, only on the Mac so far):
- If the colour search loses an object seen in the last 1.5 s, **search for its shape** in a wide window around where it was last seen.
- If the shape search finds it, **learn its new colours as an extra look** (up to 4 per object). The next flash is then found by colour straight away.
- If a box is refused as `empty`, **try once more with the box 1.5× bigger**.

| Case (on target) | Rec 1 old → new | Rec 2 old → new |
|---|---|---|
| Exact box, once | 27% → **96%** | 21% → **72%** |
| Rough box, once | 18% → **91%** | 14% → **88%** |
| Rough box every 15 s | 36% → **91%** | 46% → **88%** |

"Wrong thing" (locked onto something else) went from 0–7% to 3–4%. Recording 2 was made **after** the fix was written, so it is a fair check.

**Limits, honestly:**
- This is **one game**. Off Line has its own public solver on Kaggle, so its score won't change. The fix matters only for unseen games whose objects flash, tint or animate, and we can't see those.
- A tracker that follows objects better doesn't automatically mean higher scores. The controllers that use it have to do something useful with it.
- **Next:** test a second game (Asteroid) before turning this into a Kaggle patch.

**Lesson:** a cheap test with true labels found a real weakness in 10 minutes. Reading the code (Entry 40) only guessed at it ("no relearning when an object changes look").

---

## Entry 44 — 25 December 2026 — Mac test, game 2: Asteroid Capitalist

**Labels.** Asteroid is a Phaser game. The bundle already keeps the whole game in a variable that our score reader exposes, so the recorder reads the **player ship's sprite bounds** through the camera. Two lessons on the way:
- The menu starts on a click on its text (at about 2/3 height), not in the centre.
- **Pausing the game and then taking a screenshot gave wrong labels**: the picture was a frame or so older than the position. The fix is to copy the canvas **inside the game's own `postrender` event** and read the position in the same moment. After that, the labels sat exactly on the ship, checked by eye on 8 zoomed frames. (Always check labels by eye before trusting a test.)

**Result** (on target = within half the ship's size; 2 recordings):

| Case (on target) | Game 1: v27 → our fix | Game 2: v27 → our fix |
|---|---|---|
| Exact box, once | 56% → 56% | 49% → 49% |
| Rough box, once | 62% → 62% | 52% → 52% |
| Rough box every 15 s | 65% → 65% | 71% → 71% |

- **Our Off Line fix changes nothing here.** It neither helps nor hurts. It only acts when the object is lost, and on Asteroid the object is never lost.
- **Asteroid has a different weakness: the wrong thing.** The tracker almost always finds *something*, but 27–49% of the time it's not the ship. The ship's body is grey and white, like the **grey asteroids**. When the ship blinks after a hit, the tracker jumps to an asteroid and stays there, because it prefers to stay near its last spot. Once it's there, the asteroid scores **0.8** while the tilted real ship scores only about **0.7**. The tracker stores the shape only at 90° turns, and the ship rotates freely.
- The coach re-boxing every 15 s helps (game 2: 49% → 71%).

**A second fix we tried and dropped:** store the shape every 30° and switch to any candidate that scores 0.08 higher. Asteroid got much **worse** (on target 56% → 29%), because it switched onto other look-alikes. Off Line was unchanged or slightly worse. Removed.

**Where this leaves us:**
- Fix 1 (shape fallback + extra looks + bigger retry): big gain on Off Line, no change on Asteroid, and no harm seen on either. It's worth making into a Kaggle patch ("ours2").
- "Look-alike steals the lock" is a real open problem. The simple switch rule fails. Ideas for later: count colours that appear in *new* objects as "not the player's", or trust a candidate more when it moves the way the keys pressed say it should.

**Lesson:** a fix that helps one game can do nothing on another, and a second "obvious" fix made things worse. Without a test with true labels we would have shipped it.

---

## Entry 45 — 25 December 2026 — "ours2" built: ours1 + sturdier looks tracker

- `tools/patch_looks_ours2.py` applies the whole ours1 patch, then adds **fix 1 from the Mac test** (Entries 43–44) as a class `LooksFix(Looks)`, behind the switch `GGA_LOOKFIX` (default on). It writes `kaggle/looks_ours2_notebook.ipynb` (gitignored: it holds others' code).
- What it does:
  - an object lost within the last 1.5 s is searched for **by shape** around its last spot;
  - when found that way, its new colours become an **extra look** (up to 4);
  - a coach box refused as `empty` is tried again **1.5× bigger**.
- Only the single-object path (`s.see`) changes. `s.all` is untouched.

**Checks on the actual notebook code.** We cut the tracker section out of the patched agent cell and ran the Mac test on it directly:
- On target, Off Line: 96% / 72% (exact box), 90–91% (rough box). Asteroid: unchanged, at 49–71%. These are the same numbers as the prototype.
- `GGA_LOOKFIX=0` gives exactly the v27 numbers (27% / 18% / 36%), so the switch really restores the original.
- Speed: median **10 ms** per check (v27: 6 ms), worst 30 ms. Controllers check every 200 ms, so this is fine.
- All 21 code cells parse; 9 "ADDED BY US" markers.

**Honest expectations:** the tracker is only used by coach-written controllers, and only on games where it matters. On the leaderboard this may be anywhere from +0 to a few hundredths, and with 1 submission a day we'll need 2 runs to judge it. It goes in after ours1's two runs, so the earliest is 27 Dec.

**On Kaggle (25 Dec, ~14:40):**
- Made "GGA looks + ours2" with Copy & edit of ours1, then imported the file. All 5 inputs survived the first import this time.
- The import reset the accelerator to "None", so we set it back to **RTX Pro 6000** (same as ours1). Check this after every import.
- The test save ran in 160 s. The log shows `ours1: replan True | objects-name fix True`, `ours2: looks fix True` and `Loaded agent: Agent`, with no errors. Same container as ours1. Kaggle shows +87 / −3 lines against ours1, which is our new tracker class plus the title cell.
- Ready to submit; earliest is 27 Dec, after ours1 run 2.

---

## Entry 46 — 26 December 2026 — ours1 run 1: 0.371

- "looks + ours1" run 1 scored **0.371**. The looks base got 0.374 and 0.372 (mean 0.373). That's well inside the noise (SD about 0.019): no sign of harm, and no sign of a gain.
- Today's single submission is **on hold**. ours2 contains everything in ours1 plus the tracker fix, so it may be the better use of the slot than ours1 run 2. Waiting for the user to choose.
- **Decision:** today's slot went to **ours2 run 1** instead of ours1 run 2, because ours2 contains everything in ours1. Submitted 26 Dec ~08:39; exactly one entry, "Notebook Running". ours1 stays at one run (0.371).

---

## Entry 47 — 26 December 2026 — A test bench on Kaggle's GPU

**Why:** 1 leaderboard submission a day plus a run-to-run spread of about 0.02 means small gains can't be measured. Scored runs don't use the 30 GPU-hours a week, so ordinary "Save Version" runs are free testing capacity.

**What we found in the code first:**
- The notebook already has a switch, `FULL_COMMIT`, to start the model server in a normal save run.
- It already installs Chromium and a virtual screen, and the competition data includes the 4 sample games. So the notebook can play games itself.
- The harness's own runner (`gga/game.py`) loads the agent in a separate process from a file. But our agent lives in notebook cells, so the bench calls the agent **in the same process** and otherwise follows the runner step for step. One agent object plays every game, as in the evaluation.

**What we built:**
- `tools/bench/bench_core.py`: plays one game with any agent object and scores it with our local readers. It also schedules every game under every config, flipping the order from game to game, and writes `bench_results.jsonl`, a summary and videos.
- `tools/bench/mac_check.py`: a Mac check with a random-key agent. Result: 149 decisions per 30 s (5 per second, as in scoring); scores read correctly; the schedule alternates correctly.
- `tools/patch_bench.py`: turns ours2 into `kaggle/bench_notebook.ipynb` (gitignored). It sets `FULL_COMMIT = True`, replaces the serve cell with the bench, and writes the two helper files into the notebook. It writes **no submission file**, so it can't be submitted by mistake.
- Configs switch our flags **between games at run time**: `base` = v27 behaviour, `ours2` = all of our changes. Checked offline: switching `Looks` back gives the v27 class, and the agent creates `Looks()` fresh in `_new_game`, so the switch takes effect per game.
- Games: Off Line, Asteroid Capitalist, Blarglike (the ones our readers score), 10 min each, with the **generic agent** (start step + Qwen, no scripted solvers). One round = 3 games × 2 configs ≈ 70 min of GPU.

**On Kaggle:**
- "GGA bench" was made with Copy & edit of ours2 plus an import. The first import dropped all inputs; the second brought all 5 back (same as with ours1).
- We set the RTX Pro 6000 again. Version 1 queued at ~09:38 on 26 Dec.

**Honest limits:** 3 sample games are not the 16 secret ones, and 1 round is still noisy. The bench is for spotting big effects and breakages fast, not for proving +0.01.

---

## Entry 48 — 26 December 2026 — The look-alike problem: root cause found, two fixes failed

**What really happens on Asteroid** (frame-by-frame trace against the true positions):
- It isn't blinking. **The ship dies** (frame 12), and the game moves it off-screen. The tracker stays on the **explosion spot** for 2–3 s, then drifts onto a grey asteroid flying past.
- The ship **respawns somewhere else** 3 frames later. The tracker never goes back to it: the real ship, tilted, scores about 0.7, which isn't clearly better than what it's already locked onto.
- Off Line has the same pattern in a mild form: after a crash, the player restarts in the middle of the screen.

**Fix 3: "no far jumps for 1 s after a loss".** Worse. It blocked the respawn jump, so the tracker stuck to the death spot. Off Line fell from 96% to 65% on target, because it blocked the restart jump there too.

**Fix 4: "switch to a clearly better match anywhere when the current lock is weak".** We tried 4 settings (weak below 0.6 or 0.7; better by 0.1 or 0.2). Off Line was unchanged. Asteroid was mixed or worse: exact box 56% → 30–46%, with one rough-box case 65% → 79%. No setting wins overall.

**Decision:** no "ours3" from this. We don't keep tuning thresholds until one recording happens to look good; that would be fitting the noise of 2 recordings.

**What we learned:**
- Respawns are the real enemy of appearance tracking. The right signal is probably "the scene changed a lot / the player died", not colour or shape.
- The coach re-boxing every 15 s is what rescues the tracker today (Asteroid 49% → 71%). A cheap, testable idea: ask the coach to re-box sooner when the tracker reports that an object stopped moving or became uncertain. It costs model calls, so the GPU bench should judge it, not the Mac test.

---

## Entry 49 — 26 December 2026 — First bench run: it works; one round is too noisy to judge

**What the bench is:** a Kaggle notebook (never submitted) that starts the same Qwen model as our submission and plays sample games with two settings, switched per game. **base** = v27 looks. **ours2** = ours1 fixes + the sturdier tracker. 3 games × 2 settings × 10 min, on the RTX Pro 6000. It took 72 min (about 10 min of that is model loading).

**It worked:** model ready at 594 s, all 6 games ran, 0 agent errors, and the scores were read on Kaggle (none missing).

| Game | base | ours2 |
|---|---|---|
| off_line | 0.060 (raw 47) | 0.095 (raw 74) |
| asteroid_capitalist | 0.191 (raw 1100) | 0.189 (raw 1090) |
| blarglike | 0.003 (raw 4) | 0.003 (raw 4) |
| **mean** | **0.085** | **0.096** |

Steps per game: 1000–2400, not 3000. That's expected: the game runs in real time, and any decision slower than 0.2 s skips grid points. The real scoring uses the same rule, so it isn't a bench bug.

**Honest reading:**
- The whole +0.011 comes from one Off Line game. Asteroid is a tie. Blarglike scores near zero with both settings, so it can't tell anything apart.
- With 1 round, one lucky game decides it. This doesn't yet prove ours2 is better.
- We now know the bench gives sane numbers, so more rounds on Off Line and Asteroid (and swapping Blarglike for Cavebots) would give a real answer. Each round of 3 games × 2 settings costs about 1.2 GPU-hours of the weekly 30.

**Update, later on 26 Dec:** ours2 run 1 scored **0.377** on the public board. That's our best yet (looks 0.374 and 0.372; ours1 0.371). The gap is only +0.004 over the looks mean, well inside the ~0.019 run-to-run noise, so it's "not worse" rather than "proven better". Run 2 is scheduled for 27 Dec.

---

## Entry 50 — 26 December 2026 — Where the general agent loses points

**The board has moved.** #1 is 0.588 and #50 is 0.439. We're #979 of 3,661 at 0.377. The best public notebook is still 0.429 (a best-of-many), so the top teams' methods aren't public.

**The bench played without game scripts.** That makes it a test of the general agent, which is exactly what the 16 hidden games get.

**A helper read the agent code; I checked the key lines myself:**
1. **Steering controllers overshoot** (checked in code). The coach prompt says to return `''` "when close", but `''` means *keep the current input*. A hold with no length lasts 1.6 s (`TRAIL_HOLD_MS`). So "I'm close, stop" actually means "keep turning for up to 1.6 s". That fits Off Line (we stay on the line 8–12 s; a human manages ~130 s).
2. **Turn-based mode needs a mouse move** (checked in code). Arrow-key turn games like Blarglike never get it. It was made mouse-only on purpose after 2048 went badly slow in turn mode, so changing it is riskier.
3. **We don't measure how much of each game the controller drives.** Cheap to add to the bench.

**From the forum:** a team that consistently scores 0.392–0.406 says agents stall at 0.36–0.38 because of an unstable control loop, not missing game knowledge. Their fixes: resume the controller after a short hit flash, a stagnation nudge, and never letting a weak new controller replace a strong one. That supports idea 1.

**Next candidate (ours3):** make `''` release the movement keys, and teach short taps (`hold ArrowLeft 60`) for small corrections. It's generic, cheap, and can be checked on the Mac before the GPU bench.

**Update: ours3 built and on the bench.** `tools/patch_looks_ours3.py` (flag `GGA_STEERFIX`, on by default) adds 36 lines to the agent and removes none:
- The prompt now says `'wait 50'` when close (let go) and short taps like `'hold ArrowLeft 80'` near the target.
- In the code, a controller that returns `''` right after an open-ended arrow/WASD hold has its keys released once. Fire, mouse and timed holds behave as before.
- It also counts controller calls and releases, so the bench can show how much of each game the controller drives.

Mac check: the real controller-step code was given a scripted sequence of replies. v27 kept holding through every `''`; ours3 released after the arrow holds only. The harness rules confirm that a new reply replaces a running hold and releases its keys.

Bench Version 2 was queued at 16:57: ours2 vs ours3 on Off Line and Asteroid, 3 rounds each (our readers can't score Cavebots; Blarglike scored zero for both versions last time, so it can't tell them apart). Expected ~2.2 GPU-hours.

---

## Entry 51 — 26 December 2026 — ours3 on the bench: no real difference

**What ours3 is:** ours2 plus a steering fix. When a controller says "close enough" right after an open-ended arrow hold, ours3 lets go of the keys instead of holding them for up to 1.6 s. The coach prompt also asks for short taps near the target.

**Bench Version 2:** 12 games of 10 min, generic agent (no game scripts), RTX Pro 6000, 7,810 s, 0 errors. The model was ready at 396 s.

| Game | ours2 (3 rounds) | ours2 mean | ours3 (3 rounds) | ours3 mean |
|---|---|---|---|---|
| off_line | 0.060, 0.108, 0.073 | 0.080 | 0.059, 0.059, 0.109 | 0.076 |
| asteroid_capitalist | 0.194, 0.201, 0.122 | 0.172 | 0.153, 0.285, 0.177 | 0.205 |
| **all 6** | | **0.126** | | **0.140** |

**The key number:** the release fired only **8 times in the whole bench**, all in ours3's first Off Line game, which scored 0.059. After that the count stayed at 8, while the controller was called about 13,800 times across all games. So the case we fixed (`''` right after an open-ended arrow hold) almost never happens: the coach's controllers mostly send timed holds or other keys.

**Honest reading:**
- Off Line is a tie (0.080 vs 0.076).
- Asteroid looks better for ours3 (+0.033), but that rests on one 0.285 game, and the round-to-round spread inside each version is 0.08–0.13. The code fix never fired in Asteroid, so any change there came only from the reworded prompt, or luck.
- The +0.014 overall is far smaller than the spread. **Not a clear win.** The scheduled submission stays ours2 run 2.

**What we learned:**
- The "steering overshoot" idea was right in theory but rare in practice. A cheap count told us that before we spent a submission on it.
- 3 rounds still isn't enough to separate changes this small. A change has to move scores by much more than 0.1 per game to show up on this bench.
- Run order was mixed (ours2, ours3, ours3, ours2, …), so time-of-run effects are balanced out.
- The run used "Latest Container Image" (the import had changed the environment setting). It still ran cleanly.

**Update, 27 Dec morning:** ours2 run 2 was submitted at about 5:52am, right after the daily limit reset, and it's now running. Run 1 scored 0.377, against looks 0.373 (mean of 0.374 and 0.372) and ours1 0.371. Run 2 will show whether 0.377 holds up or was luck.

---

## Entry 52 — 27 December 2026 — Swarm: small tweaks can't show on the board

**The big find: a public study of 68 submissions** (goodpjw's notebook "Many Versions, No Clear Gain"). The author submitted 19 versions of the same Qwen actor + coach + controller design, 68 times in all:
- The mean was **0.362**, with a standard deviation of 0.019. No version could be shown to be better than another (p = 0.64).
- What they tried: longer and shorter coach thinking, bigger memory, score nudges, a controller ledger, stall recovery, a "lab" that tests controllers on a recording, and looks.
- The "0.414" in the title is the **best of 68 runs**. 80% of the runs fell between 0.341 and 0.384.
- Other public notebooks show the same thing. The one at 0.420 now has a *current* score of 0.355 (its 0.420 came from version 70 of 89), and one notebook is titled "Variance 0.332–0.409".

**What it means for us:**
- Our looks-based runs (0.374, 0.372, 0.371, 0.377; mean 0.374) are already a bit above that 68-run mean.
- Public notebook scores of 0.40–0.43 are lucky best picks, not better code.
- The leaders at 0.55+ must be doing something structurally different, not tweaking this design.

**The two helpers (both checked against the code):**
1. **Coach fallbacks (84 of 509 calls).** A fallback happens when the first reply is cut off, empty, or lacks SCREEN. It is replaced by a weaker no-thinking retry, and the code doesn't record which of those three it was. Thinking and the answer share one 3,000-token cap. A cheap fix is to record the reason and add headroom. But goodpjw's tests of thinking length (700 / 1200 / 3500) showed nothing on the board.
2. **Controller rollback isn't feasible as designed.** The only progress signal is the coach's free-text SCORE every ~6 s, which is too weak to compare two controllers. ctl_resume and ctl_scene_stop are 0 because the scene-change test needs a 22% change over the *whole frame*, which almost never happens. goodpjw saw the same: their resume fix fired 0 times in 24 runs.

**A rule from the hosts** (forum post "Evaluation details"): a reply must arrive within about **130 ms** to catch the next decision point. Our games got only 1,500–2,700 of 3,000 decision points, so the agent misses many.

**Decision:** stop spending daily submissions on small tweaks. They can't be told apart from noise. The next step should be a structurally different idea, or nothing.

---

## Entry 53 — 27 December 2026 — Speed: the agent waits on purpose

**Question:** why does the agent act on only 1,500–2,700 of the 3,000 decision points in a 10-minute game?

**How the game clock works** (checked in `data/gga/lockstep.py` and `game.py`): the game never waits. A reply takes effect at the first decision point after it arrives. To catch the very next point it must arrive within about 130 ms. A late reply isn't lost; it just lands later, and the old keys stay held meanwhile. The agent always gets the newest frame, never a queued old one.

**The main find** (a helper traced it; I checked the lines myself): the agent's `step()` **sleeps until 0.25 s have passed** whenever the AI model makes the move (`time.sleep(pad - thought_s)`, `ACT_SECONDS = 0.25`). 0.25 s is past the 130 ms window, so every such reply uses two decision points. The original author did this on purpose, so that runs repeat the same way ("replies padded to fixed wall-time slots").

**This matches the bench log.** "think" there is the *median* time per step:
| Who drove most of the game | Median step | Decision points used |
|---|---|---|
| The AI model each step (ctl_calls ~100–170) | 0.254 s | ~1,540, about half of 3,000 |
| The controller (ctl_calls 1,300–2,400) | 0.04–0.06 s | 2,000–2,700 |

The controller path has no sleep. Its lost points come from a slow tail: occasional steps that also build a coach request, compile and test a new controller, or run the tracker. The code alone can't say how long each of those takes.

**What we don't know yet:** how long the model really takes *before* the sleep. If it's under ~130 ms, removing the sleep doubles the decisions in model-driven play. If it's 130–330 ms, removing it changes nothing, and only an asynchronous actor (answer "keep current input" now, apply the model's answer later) would catch more points.

**Ranked options:**
1. Measure first: log the time before the sleep, and the mode, for every step (cheap, no behaviour change).
2. Lower the sleep from 0.25 s to about 0.12 s (one line). It only helps if the model is fast enough.
3. Asynchronous actor: more answered points, but the extra replies just keep the current input; the model doesn't decide faster.
4. Smaller actor image: maybe faster, maybe less accurate.

**A caution:** decision points are a clean measurement (not noisy like scores), but more points doesn't automatically mean a better score.

**Update: the speed test is running.** `tools/patch_bench.py speed` builds a bench with ours2 behaviour that plays Off Line and Asteroid once each with the actor's sleep at **0.25 s** (as shipped) and at **0.12 s**: 4 games, about 50 minutes. A small wrapper times every step: "raw" is the agent's own time *before* the sleep, split by mode (model move, controller, turn, start step). After each game it prints the median, 90th percentile, slowest step, and the share under 130 ms. Checked on the Mac with fake steps; the two older bench notebooks build byte-for-byte the same as before. Queued as GGA bench Version 3 ("speed test pad 0.25 vs 0.12"). Kaggle dropped the notebook's inputs on the first import; a second import with a longer wait brought them back.

---

## Entry 54 — 27 December 2026 — Speed test: the model itself is the slow part

**Run:** GGA bench Version 3, 2,907 s, 0 errors. The model was ready at 420 s. Off Line and Asteroid were played once each with the actor's sleep at 0.25 s (as shipped) and at 0.12 s.

| Game | Sleep | Decision points used | Model moves | Model's own time (median / 90%) | Controller moves | Controller time (median) | Score |
|---|---|---|---|---|---|---|---|
| Off Line | 0.25 | 2,172 | 662 | 0.262 / 0.321 s | 1,366 | 0.030 s | 0.105 |
| Off Line | 0.12 | 2,721 | 258 | 0.251 / 0.285 s | 2,404 | 0.035 s | 0.060 |
| Asteroid | 0.12 | 2,304 | 298 | 0.364 / 0.446 s | 1,940 | 0.050 s | 0.127 |
| Asteroid | 0.25 | 1,728 | 483 | 0.429 / 0.626 s | 1,144 | 0.056 s | 0.208 |

"Model's own time" is measured *before* the sleep.

**Answers:**
1. **The model is never fast enough.** 0% of its moves came in under 130 ms. It takes 0.25 s in Off Line and 0.36–0.43 s in Asteroid on its own, so the 0.25 s sleep costs almost nothing. Each model move uses 2 decision points (Off Line) or 2–3 (Asteroid), whatever the sleep.
2. **More points with 0.12 s, but not because of the sleep.** The pad12 games happened to have far fewer model moves (258 vs 662; 298 vs 483) and more controller moves. Controller moves always catch the next point (98–100% under 130 ms). Only the short sleep on "unstick" moves really changed (0.25 → 0.12 s).
3. **Why controller games still lose points:** not because the controller is slow (its 90th percentile is 0.035–0.060 s). Every lost point comes from model moves. A quick tally confirms it: in game 1, 662 model moves × ~0.4 s plus 1,366 controller moves × 0.2 s adds up to the whole 10 minutes.
4. **Coach:** not slower with 0.12 s. It made 58 calls in Off Line at 0.12 s vs 43 at 0.25 s, and 42 in Asteroid at 0.12 s (with 14 fallbacks); the last game's count wasn't printed.

**Scores mean nothing here** (one round each; earlier tests showed ±0.1 swings between rounds).

**Reading:** removing the sleep is pointless, so keep 0.25. The real limit is how long the model takes for one move: 0.25–0.43 s, against a target under 0.13 s. To get there, the model call would have to be 2–3 times faster: for example a smaller picture (now up to 1,024 px on the long side), no second "stall" picture, or shorter answers. Even then it only helps while the model is driving, which was 15–40% of moves here. The controller already plays at full speed.

**Update: picture-size test running.** `tools/patch_bench.py picture` shrinks only the *model's* screenshot for its own moves: 1,024 px (as shipped), then 640, then 448 on the long side. The coach still sees 1,024. Clicks use a 0–999 grid, so a smaller picture doesn't move where they land. The sleep is 0.12 s for all three, so the decision-point counts reflect the real speed. Every model-move call is timed, along with how long its answer is and whether a second "stall" picture was sent. That shows whether the time goes into reading the picture or writing the answer. Checked on the Mac with stubs (the coach's picture stays 1,024; the setting is restored after each call). Queued as GGA bench Version 4: 6 games, about 70 minutes. Again Kaggle dropped the inputs on the first import and kept them on the second.

**Update, 27 Dec evening:**
- **ours2 run 2 scored 0.376** (run 1: 0.377). ours2 is steady at about 0.377, our best. All five looks-based runs fall between 0.371 and 0.377.
- **The picture test (Version 4) failed before any game.** Loading the 185 GB of model files never finished, so the model wasn't ready after 25 minutes and the bench stopped itself. In Version 3 the same step took 264 s. Our test code runs only after the model is ready, so it never ran: this was Kaggle's storage, not our change. It used about 25 minutes of GPU. Re-run as Version 5 ("picture test rerun") with the same code.

---

## Entry 55 — 28 December 2026 — Smaller picture: a bit faster, still far from 130 ms

**Run:** GGA bench Version 5 (re-run of the failed Version 4), 4,110 s, 0 errors. The model was ready at 389 s. Off Line and Asteroid were played once at each model-picture size (1,024 / 640 / 448 px on the long side). The sleep was 0.12 s throughout, and the coach always saw the full picture.

| Game | Setting | Real picture | Model calls | Model time (median / 90%) | Answer length (median) | Decision points | Model / controller moves | Score |
|---|---|---|---|---|---|---|---|---|
| Off Line | 1,024 | 550 px | 1,021 | 0.231 / 0.320 s | 13 chars | 1,701 | 987 / 378 | 0.065 |
| Off Line | 640 | 550 px | 352 | 0.244 / 0.293 s | 19 | 2,612 | 352 / 2,222 | 0.060 |
| Off Line | 448 | 448 px | 134 | 0.194 / 0.220 s | 18 | 2,858 | 134 / 2,707 | 0.041 |
| Asteroid | 1,024 | 1,024 px | 604 | 0.344 / 0.395 s | 35 | 1,414 | 602 / 649 | 0.149 |
| Asteroid | 640 | 640 px | 399 | 0.304 / 0.433 s | 36 | 2,162 | 392 / 1,556 | 0.193 |
| Asteroid | 448 | 448 px | 469 | 0.226 / 0.421 s | 13 | 2,281 | 460 / 1,719 | 0.188 |

**Surprise:** in Off Line the model's picture is only 550 px to begin with (the cropped game view is small), so the "1,024" and "640" settings sent the **same** picture there. Only 448 actually shrank it.

**Answers:**
1. **A smaller picture is a little faster, not enough.**
   - Off Line: 550 → 448 px took the model from ~0.23–0.24 s to 0.19 s (about 18% less).
   - Asteroid: 1,024 → 640 → 448 px went 0.34 → 0.30 → 0.23 s (about 35% less in total).
   - **No size got even one model move under 0.13 s (0% in all six games).** The best median was 0.19 s.
2. **Both reading and writing cost time; reading is the bigger chunk.**
   - Picture size matters: at the same answer length (35–36 chars), Asteroid at 640 px was 0.04 s faster than at 1,024 px.
   - A second "stall" picture always made it slower (e.g. 0.34 → 0.43 s, 0.30 → 0.50 s).
   - Longer answers cost too: inside one game, answers over 12 characters took 0.01–0.06 s longer than short ones.
   - Part of Asteroid's 448 gain is that its answers happened to be short there (13 chars vs 35), so the picture alone gave less than the 0.12 s drop suggests.
   - Even a small picture with a short answer still takes ~0.18–0.21 s. That floor is the model's fixed cost for one call.
3. **Decision points went up** (Off Line 1,701 → 2,612 → 2,858; Asteroid 1,414 → 2,162 → 2,281). As in entry 54, though, the main reason is that these games had far more controller moves and fewer model moves. A faster model explains only a small part of it.
4. **Quality can't be judged from this.** One round per size, and earlier tests swung ±0.1 between rounds. The small picture could make the model see worse (small game pieces, text), and this test can't show that. The 448 Off Line score (0.041) was the lowest, but that's one round.

**Reading:** shrinking the picture can't get the model to 130 ms. At best it saves 0.04–0.1 s per model move, and only in games with large game views. The speed path is mostly closed for this model: the 130 ms window is out of reach, so the agent will always miss 1–2 decision points per model move.

**Recommended next step:** don't change the submission based on this. The only cheap, low-risk option is a 640 px model picture: no change in small-view games, about 12% faster in large-view ones. It's only worth trying if a 3-round bench showed scores holding up. Otherwise keep ours2 (0.377) as the main entry.

---

## Entry 56 — 28 December 2026 — How the top teams might be doing it

**The board today:** #1 Daniel Franzen 0.588, #2 0.574, #3–#7 0.505–0.515. We're #1024 at 0.377, with about 20 teams on the same score. None of the top 10 has shared a method. These notes come from 6 forum posts (read 28 Dec).

### 1. The real gap is on the hidden games

A forum comment (CPMP) gives the math. The 4 sample games are 1/4 of the public board, and the public scripts score about 1.0 on them. So:

> public score ≈ 0.75 × (score on hidden games) + 0.25, which gives hidden ≈ 4/3 × (public − 0.25)

| Who | Public | Estimated score on unseen games |
|---|---|---|
| Us (ours2) | 0.377 | **0.17** |
| 28th place (mean 0.40) | 0.40 | 0.20 |
| #5–#7 | ~0.51 | 0.35 |
| #1 | 0.588 | **0.45** |

People who submit with no sample scripts report 0.10–0.20 (0.115, 0.13–0.15, ~0.16 on average, 0.195). So our 0.17 is normal for this Qwen design. The leader is about **2.5× better on games it has never seen**. That's a different kind of agent, not a tweak.

### 2. What stronger teams say they do

- **Test on many games, many times** (28th place, mean ~0.40): "a 22-game local dev set and a simulator; I judge every change on repeated runs".
- **Small game-type modules with no model in them:** the same team has a "model-free pilot" for one-button flying games. It scored 0.97 locally on a game where their model agent scored 0.
- **The model writes code, the code plays.** One team describes "small programs react on every tick, and a model writes them on the spot for each new game". huikang hints at the same thing: an agent "could spend two minutes writing a solver". This sidesteps the 130 ms problem from entries 54–55, because code reacts in milliseconds. Our stack already has a coach-written controller, but it's used in a limited way.
- **A self-tuning supervisor** ("APC" post): 7 listed runs between 0.392 and 0.406, tested on a 14-game lab. The runs are hand-picked (their other versions scored 0.374–0.387), and the write-up is mostly jargon, so treat it with care.

### 3. Things other teams measured that hurt
- Reflexes that override a healthy model: 0.305 vs ~0.36.
- Detecting game over and restarting: 0.22. It gave false alarms on slow and puzzle games.
- Copies of public notebooks scored 0.32–0.36 against the authors' "best" of 0.39–0.42. Same lesson as entry 52.
- The model server can take 550–940 s to start (our runs: 389–574 s). One team plays in a degraded mode until it's ready.

### 4. A tool we didn't know about: the GGA Practice Pack
The Kaggle dataset `teddybrown414/gga-practice-pack` has **14 more open-licence browser games** in 12 genres (2048, Radius Raid, Space Huggers, Canvas TD, Klondike, Canvas Cruiser, PuttLab and others). Each has a score reader in the harness's own format, and they run offline in the official harness. Three of them (bounce_back, pulsegrid, a_dark_room) score 0 for everyone. That leaves **11 usable new games plus our 4 samples**, against the 3 we've been benching on. It can be added to a Kaggle notebook as an input, so nothing needs downloading to the Mac.

### Reading
- Our tweaks so far all landed inside the noise because the agent's real skill on new games (~0.17) is the same as everyone else's using this design.
- The top teams are 2–3× better on unseen games. The public hints point to (a) testing on many games, (b) code that reacts fast instead of the model clicking, and (c) small generic modules for whole game types.

**Recommended next step:** add the practice pack to our bench and run ours2 once on all 15 working games (11 practice + 4 samples, scripts off). That's about 2.5 h of GPU. It shows which game types we score 0 on. Then pick one type and build a generic module for it (for example "the coach writes a fast tick program"), and judge it on the games of that type, not on the board.

## Entry 57 — 28 December 2026 — Practice test: ours2 on 14 games

GGA bench Version 6 (bench only, never submitted). It played ours2 once on 11 GGA Practice Pack games plus 3 sample games, with no game scripts. Run time was 9,205 s, the model was ready at 458 s, and the log said `practice pack: 11 games, 11 readers`. All 14 games ran with 0 errors and no Traceback.

| # | Game | Genre | Score | Raw | Steps | Think |
|---|---|---|---|---|---|---|
| 1 | g2048 | Puzzle | 0.398 | 3184 | 2488 | 0.061 s |
| 2 | black_hole_square | Puzzle | 0.583 | 7 | 2940 | 0.036 s |
| 3 | radius_raid | Shooter | **0.022** | 870 | 2885 | 0.058 s |
| 4 | zero_volt_x | Shooter | **0.058** | 1150 | 2755 | 0.065 s |
| 5 | space_huggers | Platformer | **0.044** | 122 | 2267 | 0.073 s |
| 6 | elematter | Tower Defense | 1.000 | 20 | 1893 | 0.043 s |
| 7 | canvas_td | Tower Defense | 0.320 | 95 | 994 | 0.405 s |
| 8 | progress_knight | Simulation | 0.125 | 50 | 1620 | 0.27 s |
| 9 | klondike | Card | 0.096 | 5 | 2846 | 0.041 s |
| 10 | canvas_cruiser | Racing | 0.280 | 1.4 | 2367 | 0.053 s |
| 11 | puttlab | Sports | 0.100 | 1 | 2574 | 0.042 s |
| 12 | off_line | Racing (sample) | 0.074 | 58 | 2688 | 0.038 s |
| 13 | asteroid_capitalist | Action (sample) | 0.144 | 830 | 2485 | 0.055 s |
| 14 | blarglike | Roguelike (sample) | **0.001** | 2 | 2635 | 0.055 s |

**Mean over the 14 games: 0.232.**

### Reading
- **Near 0:** both shooters (0.02 and 0.06), the platformer (0.04) and blarglike (0.00). These are fast real-time games where you dodge, aim and jump. The model answers in about 0.2 s, which is too slow for them (entries 54–55).
- **Low:** card (0.10), sports (0.10), simulation (0.13), and the samples Off Line (0.07) and Asteroid (0.14).
- **Decent:** puzzles (0.40 and 0.58), tower defense (1.00 and 0.32) and Canvas Cruiser (0.28). These are slow or turn-based games where thinking speed doesn't matter.
- elematter's 1.0 is probably an easy cap, not real skill.
- Caveats:
  - This was one round, so each number is noisy (±0.05 or more on most games).
  - The practice games aren't leaderboard games; they just stand in for the unseen ones.

**Best target for one generic module: real-time action (shooter/dodger, then platformer).** There are 3 games here near 0 and the sample Asteroid is low too. Shooters and action games are likely common in the hidden set, and the cause is clear (the model is too slow). The idea is a model-free module that reacts every frame: move away from nearby dangers, keep shooting, and aim at the nearest target. Another team measured that reflexes overriding a healthy model cost −0.06 (entry 56), so the module must switch on only for games the coach classifies as real-time shooters, and be judged on radius_raid, zero_volt_x, space_huggers and asteroid_capitalist, not on the board.

**Recommended next step:** design that shooter module and test it on those 4 games (2 rounds) before touching the submission.

## Entry 58 — 28 December 2026 — Design: a shooter autopilot

The full design is in `docs/research/shooter_autopilot.md`.

- **Found in the code:** our agent already lets the coach write a small controller (`CODE:`) that plays every 0.2 s with no model, and the coach is told to use it for shooters. Shooters still score about 0. So the weak spot is the coach writing a working controller blind, not a missing fast path. We don't yet know whether it fails on wrong colours, errors, or never writing CODE.
- **Plan:** ship our own fixed shooter autopilot. Each tick it finds me (`s.me()`), dodges moving dangers, holds fire and aims at the nearest target. The coach only fills in one line: `SHOOTER: move=… fire=… aim=… player=…`. With no line, nothing changes, which avoids the "reflexes everywhere cost −0.06" trap.
- **Logging:** controller and autopilot counters per game, so the next run explains itself.
- **Tests:**
  1. Mac, free, no model: Asteroid; also the 3 practice shooters if the pack is downloaded to the Mac.
  2. Kaggle, about 3 h: ours2 vs autopilot on 4 games × 2 rounds. It passes if the mean rises by at least 0.05 and no game drops by more than 0.03.
  3. A 14-game check for side effects.

## Entry 59 — 28 December 2026 — Practice pack on the Mac

- Downloaded the GGA Practice Pack (Kaggle dataset, 4.9 MB zip, 383 files) into `data/practice_pack/`. `data/` is not in git.
- Smoke test: `tools/bench/practice_setup.py` with the real pack, 30 s per game, random keys. All 3 shooters load and their score readers answer:
  - radius_raid: `menu`;
  - zero_volt_x: `loading`;
  - space_huggers: `playing`, raw 100 = the floor.
  - Random keys score 0: the first two need a click to start, which a random key agent never does.
- Controls (from the pack's `games.json`), as autopilot lines:
  - radius_raid: WASD/arrows move, mouse aims, hold left button to fire → `move=wasd fire=mouse aim=mouse`
  - zero_volt_x: arrows move, Z fires (vertical shoot-'em-up) → `move=arrows fire=z aim=none`
  - space_huggers: arrows move/jump, Z shoots → `move=arrows fire=z aim=facing`. Its score is 100 × level + kills, with a floor of 100 and a reference of 600. Our 0.044 meant level 1 and 22 kills, so reaching level 2 is worth about +0.2.
- All three fit the autopilot's menu, so the design needs no new fields.

## Entry 60 — 28 December 2026 — Shooter autopilot built; first Mac test: no gain yet

**Built (not submitted, not on Kaggle yet):**
- `tools/autopilot_cell.py`: the autopilot. Every 0.2 s it finds the player, scores 9 moves (8 directions + stay) against where each moving thing will be over the next 0.1–0.6 s, keeps firing and aims or lines up.
- `tools/patch_looks_ours4.py`: ours4 = ours2 + the autopilot.
  - The coach switches it on with one `SHOOTER:` line.
  - It never starts on a screen the coach calls a menu or game over.
  - It hands back after 5 s without finding the player.
  - `CODE: none` doesn't stop it.
  - New counters per game (`ap_*`, `stop_*`, `ctl_code`).
- `tools/bench/mac_check_ours4.py`: a Mac test that runs the **real agent code** with a scripted stand-in model. The coach always gives the same reply (start, and in config `ap` the SHOOTER line). The actor holds fire and clicks start every 8th call.

**Bugs the Mac test caught (fixed):**
1. A reply with both a start click and SHOOTER let the autopilot take over before the click. Now it's skipped on menu screens, and it hands back when no player is found.
2. `CODE: none` in the same reply killed the autopilot.

**First comparison** (1 min per game, 1 round, stand-in coach that never names the player):

| Game | Hold fire | Autopilot |
|---|---|---|
| radius_raid | 0.001 | 0.003 |
| zero_volt_x | 0.015 | 0.015 |
| space_huggers | 0.000 | 0.000 |
| asteroid_capitalist | 0.179 | 0.134 |

**Why no gain: it rarely knows where our ship is.**
- `s.me()` (the built-in player finder) almost never locked on.
- A looser check of our own ("which object moved the way we pressed", lag allowed) found it now and then. But Asteroid's ship drifts with momentum, and enemy formations move just as consistently, so several objects score alike.
- Without the player, the autopilot only probes and fires.
- In real games the coach names the player in OBJECTS (`s.see('player')`, the looks tracker: 49–96% of frames in the entry 44 test). The stand-in coach doesn't, so this test is harder than the real thing for finding the player.

**Next:** test the dodging and aiming on their own by giving the Mac test the ship's true position on Asteroid (`tools/looks_test/record_asteroid.py` already reads it from the game). If the autopilot can't beat "hold fire" even then, drop the idea before spending GPU hours. If it can, run the Kaggle bench, where the real coach names the ship.

## Entry 61 — 28 December 2026 — Perfect-position test: the autopilot loses to "hold fire"

**Test:** Asteroid Capitalist on the Mac, real agent code, scripted stand-in model, 1.5 min per run, 3 rounds. In config `ap`, the autopilot gets the ship's **true position** from the Asteroid scripted solver's pixel reader (`GGA_AP_ORACLE=1`), so player-finding is taken out of the question. It also now ignores things moving away from the ship, including our own shots.

| Config | Score | Raw ($) | Ship known |
|---|---|---|---|
| hold fire (aim right) | **0.200** | 1150 | — |
| autopilot + true position | 0.172 | 990 | 326 of 357 moves (91%) |

- All 3 rounds gave exactly the same numbers. On the Mac this game and our agent are deterministic, so the 3 rounds were really one. Kaggle varies because of the model.
- Even knowing exactly where the ship is, dodging plus aiming at the nearest enemy earned less than flying nowhere and firing to the right.

**Reading:** the bar we set in entry 60 isn't met, so the autopilot is **parked**. The code stays in git with `GGA_AUTOPILOT` defaulting to off, and no GPU hours were spent. Likely reasons:
1. On Asteroid, enemies come from the right and fly left, so a fixed aim to the right already hits most of them. Turning to aim at "the nearest" wastes shots.
2. A generic dodge can't predict a game's real physics (momentum) the way the hand-written Asteroid solver does.

A model-free genre module needs game-type knowledge (where enemies come from, how the ship moves), and finding the player blind is unsolved. That's more than one generic shooter controller.

**What we keep:** the Mac rig (real agent + scripted model) for checking agent changes without a GPU, the practice pack on the Mac, and the controller counters in ours4.

## Entry 62 — 28 December 2026 — Back on track: one main bet, starting with a diagnosis run

**Check-in on strategy.** Our tweaks to a copied public notebook all landed within the noise or failed (speed, picture size, autopilot), and each was judged on 1 noisy run. On unseen games we're at about 0.17 against about 0.45 for the top. From now on there's **one main bet**: *the coach writes a small program for each game, and that program plays* (the strongest public hint from top teams, and our agent half-does it already). Every change is judged on the 14 practice games × 2 runs before it gets submitted.

**Step 1: diagnosis run** (GGA bench Version 7, "diag: ours2 + counters on 4 fast games", started right away with no queue). Built by `tools/patch_bench.py diag`:
- **Agent:** ours4 with the autopilot off, which plays exactly like ours2 plus counters.
- **Games:** radius_raid, zero_volt_x, space_huggers and asteroid_capitalist, 10 min each, with video.
- **Per game it saves** every coach reply and every controller event (start, stop with the reason, reject with the code) to `/kaggle/working/bench/diag/NN_game.txt`, and one summary line in the log: replies, how many contain controller code, controller calls and errors, stops by reason, MODE live/turns.
- **Checked on the Mac first** with the scripted-model rig (the logs are written and the summary prints).
- The other bench notebooks still rebuild byte-for-byte unchanged.

The question it answers: on fast games, does the coach write controllers at all, and when it does, why do they stop?

## Entry 63 — 28 December 2026 — Diagnosis: the coach does write fast programs, and one silent bug drops them

GGA bench Version 7 ("diag: ours2 + counters on 4 fast games"): finished in 2,834 s, model ready at 334 s, 0 errors, no Traceback. The per-game files (`bench/diag/NN_game.txt`) were read in Kaggle's output viewer, without downloading.

| Game | Score | Coach replies | Programs written | Program play time | What went wrong |
|---|---|---|---|---|---|
| radius_raid | 0.043 | 94 | 8 (then "keep" 86 times) | 2895 calls ≈ 579 s of 600 (97%) | Runs almost all game. The program is reasonable (finds ship and foes by colour, keeps to the centre, aims), but the game is hard (raw 1710 vs reference 40000). Stopped twice: frozen screen. |
| zero_volt_x | 0.144 | 80 | 21 | 2750 calls ≈ 550 s (92%) | Plays most of the game, but the coach **rewrote the program 21 times** (about every 25 s), so it keeps restarting from scratch. |
| space_huggers | 0.040 | 29 | **28, none ran** | 0 | **Bug:** every reply had a ```python `def control` block but no `CODE:` label above it. The agent only looks for code after `CODE:`, so all 28 programs were silently ignored: no start, no reject, no message to the coach. |
| asteroid_capitalist | 0.172 | 64 | 11 | 1957 calls ≈ 391 s (65%) | The coach switched its own program off with `CODE: none` 6 times and wrote a new one each time. |

All replies said `MODE: live`, there were 0 rejects and 0 program errors, and no SHOOTER lines (the autopilot was off).

**Answer:**
- **Yes, on fast games the coach writes programs, and on 3 of 4 games they play 65–97% of the time.** The fast path isn't missing.
- What breaks:
  1. A **format bug**: a program without the `CODE:` label is thrown away silently. On Space Huggers that was 100% of them.
  2. **Churn**: the coach keeps replacing or switching off programs that work, so their memory is lost every 10–30 s.
  3. **Quality**: when a program does run all game (Radius Raid), it still scores low.

**Most promising single fix (cheap, safe, generic):** accept a ```python block with `def control` even when the `CODE:` label is missing, and count how often that happens. It can only turn on programs the coach already meant to run. Next after that: tell the coach to keep a working program and only change it when its counters show it's failing (less churn).

**Recommended next step:** build that fix as ours5, check it on the Mac rig (a scripted reply without `CODE:` must start a controller), then judge it properly: 14 practice games × 2 runs (about 5 GPU hours), compared against the entry 57 ours2 numbers plus one more ours2 run.

## Entry 64a — 28 December 2026 — ours5 built, test running

- **ours5** (`tools/patch_looks_ours5.py`) = ours4 with the autopilot off, plus `GGA_CODEFIX` (on by default). A reply with no `CODE:` line that contains `def control` is now read as a controller (the code block holding it). Counted as `code_nolabel`.
- **Mac check** (scripted coach that writes a ```python controller with no label, on Zero Volt X):
  - ours5 started it (`ctl_code 1`, `code_nolabel 2`), and the actor was called less because the program played (33 calls vs 59);
  - ours4 ignored it, as expected.
- **Kaggle test:** GGA bench Version 8, "ours5 test: 14 games x 2 rounds" (`tools/patch_bench.py ours5`, with the diag logs), started 18:03 with no queue and should finish around 23:00.
  - The first import dropped all inputs (known glitch); the second import plus re-adding the practice pack fixed it, checked after a reload.
  - Settings: RTX Pro 6000, internet off, 9h05m of 30h used this week.
- **How to read it:** ours5 behaves exactly like ours2 except in games where `code_nolabel` > 0, so only those can differ for a reason other than noise. The 2 rounds also show the run-to-run spread.

## Entry 64 — 29 December 2026 — ours5 test results (GGA bench Version 8)

- **Run:** 14 practice games × 2 rounds of 10 min, 17,767 s in total. The model was ready at 364 s, every game reported `errors 0`, and the mean over 28 games was **0.246**.
- **Where the fix acted** (see the correction in entry 65): in 1 of 28 games, Space Huggers round 2 (`code_nolabel` 16, meaning 16 programs without the label were started).
  - That game scored **0.256**, against 0.038 in round 1, 0.044 in the V6 ours2 run and 0.040 in the V7 diagnosis run.
  - In round 1 the coach labelled its code correctly, so the fix had nothing to do.
- **Everywhere else** ours5 behaves exactly like ours2, so those differences are noise. The noise is large:
  - 2048 scored 0.682 vs 0.248;
  - Black Hole Square scored 0.500 vs 0.167;
  - the round means were 0.274 vs 0.217.

| Game | ours5 r1 | ours5 r2 | mean | ours2 (V6, 1 run) | fix acted? |
|---|---|---|---|---|---|
| g2048 | .682 | .248 | .465 | .398 | no |
| black_hole_square | .500 | .167 | .333 | .583 | no |
| radius_raid | .074 | .024 | .049 | .022 | no |
| zero_volt_x | .016 | .051 | .034 | .058 | no |
| space_huggers | .038 | .256 | .147 | .044 | **r2 (16)** |
| elematter | 1.0 | 1.0 | 1.0 | 1.0 | no |
| canvas_td | .560 | .426 | .493 | .320 | no |
| progress_knight | .135 | .128 | .132 | .125 | no |
| klondike | .173 | .115 | .144 | .096 | no |
| canvas_cruiser | .166 | .280 | .223 | .280 | no |
| puttlab | .200 | .100 | .150 | .100 | no |
| off_line | .033 | .068 | .051 | .074 | no |
| asteroid_capitalist | .252 | .179 | .216 | .144 | no |
| blarglike | .001 | .001 | .001 | .001 | no |
| **mean** | .274 | .217 | **.246** | .232 | |

- **Lessons:**
  1. The fix works and helps when it acts. One Space Huggers game jumped about 6× once its programs ran.
  2. It acts rarely, because the coach usually does write `CODE:`.
  3. The 0.246 vs 0.232 gap is well inside the noise. One run per game cannot tell versions apart; even two runs barely can.
- **Programs ran in** radius_raid, space_huggers, off_line, asteroid and blarglike (1,800–2,950 controller calls per game). Coach programs played most of the time in these shooters, yet they still score low there. The next limit is the quality of the programs, not whether they run.
- **Verdict:** ours5 is a safe superset of ours2 (identical unless code lacks the label) with one real win. It's a reasonable submission candidate; the user decides.

**Update: ours5 submitted (29 Dec).**
- Made "GGA looks + ours5" with Copy & edit of ours2, then imported `kaggle/looks_ours5_notebook.ipynb`.
- All 5 inputs survived. Checked after a reload: RTX Pro 6000, internet off.
- The test save (Version 1) took about 4 minutes. Its log shows the ours1 and ours2 fixes on, `ours4: shooter autopilot False` and `ours5: code without CODE: label True`. The agent loaded and `submission.parquet` was written, with no errors.
- Submitted `submission.parquet` from the output page as "looks + ours5 … (run 1)". Exactly one new entry shows "Notebook Running".
- The score should arrive in about 6–7 hours. Compare it with ours2 (0.377 / 0.376). Expect a difference inside the noise (SD about 0.02) unless the hidden games often hit the missing-label case.

## Entry 65 — 29 December 2026 — An outside review of the whole project (Fable)

We asked a stronger model (Fable) to read the journal and our patch code without being told our conclusions, and to look for mistakes. Its claims were then checked against the files. Here is what held up.

**Confirmed, and important:**
1. **The leaderboard is far more precise than we thought.**
   - Identical code submitted twice scored 0.374 / 0.372 (looks) and 0.377 / 0.376 (ours2), a gap of only 0.001–0.002. All five v27-family runs sit within 0.006.
   - The "SD about 0.02" we kept quoting is goodpjw's spread across *different versions*, not the spread of one version.
   - So one daily submission is a sharp test on the hidden games, much sharper than our 5-hour practice bench.
2. **The practice bench is too noisy to judge small changes.**
   - One 14-game round mean moves by about ±0.03 (0.274 vs 0.217 for the same code). Most of that comes from 2048 and Black Hole Square.
   - Version 8 also had no ours2 arm in the same run.
   - From now on, use the bench to check that things work and to count mechanisms, not to judge scores.
3. **Entry 64 overclaimed.**
   - In Space Huggers round 1, the coach's labelled programs *did* run (30 starts, 1,996 controller calls) and the game scored 0.038. Round 2 scored 0.256, which is one level-up in a game scored as 100 × level + kills.
   - So the jump can't be credited to the fix. Also, `code_nolabel` counts replies, not starts.
   - Correct verdict: ours5 is **harmless, but its benefit is unproven**.
4. **Likely root cause of the missing label:** v27's own example in the coach prompt (`_LOOK_EX`) shows `OBJECTS: …` followed directly by `def control(s):` with no `CODE:` line. The coach copies the example. Adding the label to the example is the direct cure.
5. **Process trap: we build first and count later.** Examples are the start step (already in the base), the steering fix (8 of 13,800 calls), the autopilot (built before the diagnosis) and the codefix (acted in 1 of 28 games).
   - **New rule:** no patch until existing logs show the case happens in a meaningful share of games, plus an estimate of the points at stake.

**Smaller points, to check later:**
- With no `CODE:` line, a prose mention of "def control" now produces a "rejected" note to the coach.
- `OURS_OBJ_FIX` names like `enemy1` may not match `s.all('enemy')`. Not checked.
- docs/COMPETITION.md still says 5 submissions a day; the real limit is 1.
- Kaggle dropping inputs on import keeps happening; we need a checklist.

**What changes:**
- The leaderboard becomes the judge: one candidate a day against ours2's 0.377. Tonight's ours5 score is the first test of this.
- Next, with no GPU: compare the Version 8 round 1 and round 2 logs for 2048 and Black Hole Square (0.68 vs 0.25, 0.50 vs 0.17) to see what the agent did differently in its good runs. Build only what that comparison supports.

## Entry 66 — 29 December 2026 — Why the same code scored high once and low once (log comparison)

We read the Version 8 per-game logs (`bench/diag/NN_game_ours5.txt`) in Kaggle's output viewer. No GPU was used.

**2048 (0.682 vs 0.248):** in both runs a coach program played almost the whole game (2,477 and 2,851 controller calls). The score is the best of many games, because the game restarts after a loss.
- The good run used a **simple fixed pattern**: Down, Left, Down, Left, Down, Left, Down, Up, never Right. That's the classic corner strategy. It played many games with bests of 1,372 to 5,460.
- The bad run used a **"smarter" program** that guessed whether the board had moved (from `s.moving()`) and switched keys, including Up and Right. Its best over the whole game was 1,988.
- **Reading:** the gap comes from *which program the coach happened to write*, plus luck in the best-of-many. Nothing compared the two programs by score.

**Black Hole Square (0.500 vs 0.167):** no programs ran in either game; the model solved the puzzles itself.
- The good run solved puzzle 1 in under a minute and reached 6 puzzles.
- The bad run took about 2.5 minutes on puzzle 1, then 2–3 minutes each on "The wait" and "The push", and reached 2.
- **Reading:** the gap is luck in the model's puzzle reasoning. We found no bug.

**Found by accident — Zero Volt X run 1 (0.016):** the game sat paused on a tutorial popup for about 7 minutes. 81 of 86 coach replies describe a frozen screen.
- The game's code (practice pack `client.js`) shows the popup says **"Press S to balance energy."** The model read the pixel-font **S** as **5** and asked for "5" in every reply.
- One reply did include `tap s` in a list of keys, but in live mode the coach's ACT isn't run directly, so it probably never happened.

**How often is a game stuck like that?** We counted the coach replies whose SCREEN line says frozen, stuck, static or paused, in all 28 logs.
- **Clear case: 1 game of 28** (Zero Volt X run 1, 81 of 86 replies).
- Partial cases: Progress Knight run 1 (32 of 61, an idle game where a still screen is normal, and its score was the same as run 2) and Canvas Cruiser run 1 (11 of 36).
- Everything else: 0–12 frozen replies.

**What this means:**
- The swings in 2048 and Black Hole Square come from *which plan the model happens to pick*. Neither is a crash, a dropped program or a wrong setting.
- The only clue pointing at something buildable is 2048: two programs of very different quality, and nothing measured which one scored better. That fits idea #1 from the brainstorm (score each program and keep the best), but it rests on **one game**. Per the rule from entry 65, it's not yet enough to build on.
- "Stuck on a popup for minutes" happened in 1 of 28 games (about 4%), below the bar for a fix by itself.

## Entry 67 — 29 December 2026 — Counting program swaps in all 28 logs

**Question:** how often did the coach replace a running program with a worse one?

**Method:**
- For each of the 16 games where the coach wrote 2 or more programs, we read every program start and every coach SCORE line from the Version 8 logs, in the Kaggle output viewer with no GPU.
- Progress means the best score seen so far, taking the "best" number when the coach gives one, else the first number.
- For each swap (program A replaced by program B), we compared points per second while A ran against while B ran:
  - "Worse" means B gained less than half of A's rate.
  - "Better" means B gained more than double.
  - "Short" means one of the two programs ran less than 20 s.
- Caveats:
  - The SCORE line is the model's own reading of the screen.
  - In best-of games like 2048, later programs look worse because beating your best gets harder.
  - The viewer cuts files at about 100 KB, so 11 swaps had no score data.

**Result: 184 swaps.**

| What happened | Swaps | Share |
|---|---|---|
| Replaced within 20 s (too short to judge) | 125 | 68% |
| Score didn't move under either program | 32 | 17% |
| No score data (file cut off) | 11 | 6% |
| Swapped for a worse one | 8 | 4% |
| Swapped for a better one | 5 | 3% |
| About the same | 3 | 2% |

**Reading:**
- "Swapped for a worse program" is **rare and a coin flip**: 8 worse against 5 better, in only 16 swaps that could be judged. Idea #1 (score each program and keep the best) has little to act on as framed. **Not building it.**
- The common pattern is **churn**: 2 of every 3 programs are replaced within 20 s, before anyone could tell whether they work. It happens in 13 of the 16 program games (Space Huggers run 1: 26 short swaps; Off Line run 2: 21; Radius Raid: 13–15; Blarglike run 1: 14).
- Churn passes the "count first" rule from entry 65: it's common. What we *don't* know is whether it hurts. Space Huggers run 2 had 11 short swaps and still scored 0.256.
- The next step would be a small "keep a running program at least ~30 s unless it errors or the screen changes" rule, plus fixing the prompt example to include `CODE:`. Then judge it on the leaderboard, which entry 65 showed is precise to about ±0.002, against ours2's 0.377.

## Entry 68 — 29 December 2026 — ours6 built: correct examples, and a program plays at least 30 s

**One more check before building.** Entry 67 measured programs from one start to the next, so a "quick swap" might have replaced a program that had already stopped. Re-counted from the controller events: of the programs replaced within 20 s, **85 were still running** and only 10 had stopped first. So the churn is real.

**ours6** (`tools/patch_looks_ours6.py`) = ours5 plus two flags, both on by default:
- **`GGA_EXFIX`: the examples show the label.** *Both* example programs in v27's coach instructions start with `def control(s):` and no `CODE:` line: the one in `CTL_COACH` and the looks one in `_LOOK_EX`. They now show `CODE:` above the code. That's 1 example in the plain instructions and 2 in the looks version, where ours5 had none.
- **`GGA_KEEPMIN`: a running program plays at least 30 s.** A new program does not replace a *running* one that started less than 30 s ago.
  - A program that has stopped (frozen screen, scene change, errors, `CODE: none`, DONE) is replaced at once, as before.
  - The coach's instructions say so, and its CONTROLLER line notes when a newer program was held back.
  - Counted as `code_held`.

**Mac checks** (real agent code, scripted coach):
- Churn test: the coach sends a different program in every reply for 1.5 min. ours6 started 3 (about one every 30 s) and held 10; ours5 started all 13.
- With both flags off, all five coach instruction texts are identical to ours5's.
- The ours5 missing-label test still passes inside ours6.
- All 21 code cells parse.

**Honest expectations:**
- Nobody knows yet whether churn costs points. Entry 67 shows it's common, not that it hurts.
- A 30 s minimum could also hurt, by keeping a bad program running 30 s longer.
- The leaderboard decides: it's precise to about ±0.002 (entry 65), and ours2 sits at 0.377. ours5's score (due tonight) comes first, since ours6 contains it.

**Update: ours6 is on Kaggle, ready to submit.**
- Made "GGA looks + ours6" with Copy & edit of ours5, then imported the file. All 5 inputs survived; checked after a reload: RTX Pro 6000, internet off.
- The test save (Version 1) took about 4 minutes. Its log shows the ours1, ours2, ours4 (autopilot off) and ours5 lines, plus `ours6: examples show CODE: True | keep a running controller True 30.0 s`. The agent loaded and `submission.parquet` was written, with no errors.
- It will be submitted after the daily limit resets (30 Dec, about 5:43am), as the user asked.

**Update (30 Dec): ours5 scored 0.378.**
- ours2 scored 0.377 and 0.376, ours1 0.371, plain looks 0.374 and 0.372.
- Runs of the same code repeat within about ±0.002 (entry 65), so 0.378 is **the same as ours2, within noise**. It is not a real gain.
- That fits entry 64's numbers: the missing-label fix mattered in one game (Space Huggers) in one bench run.
- ours5 didn't hurt either. ours6 (which contains it) goes in this morning as planned.

**Update (30 Dec): ours6 submitted** at about 6:00am IST, as approved the day before. The dialog showed GGA looks + ours6, the ours6 version and submission.parquet, with 1 submission remaining.
- The submissions page shows exactly one new "GGA looks + ours6" entry, "Notebook Running". Its score is due in about 6–7 hours; the comparison is with ours5 (0.378) and ours2 (0.377/0.376).

**Update (30 Dec): ours6 scored 0.351, clearly worse.**
- That's 0.027 below ours5 (0.378) and ours2 (0.377/0.376). Same-code repeats differ by only about 0.002, so this is a real drop, not noise.
- ours6 changed two things at once, so we can't yet tell which one hurt:
  - the examples now show `CODE:`;
  - a running program is kept for 30 s.
- The 30 s hold is the likelier cause, since it keeps a bad program playing longer. That was entry 68's stated risk.
- Lesson: entry 67 showed churn is common, not that it costs points. "Fixing" it cost about 0.03.
- ours5 (0.378) stays our best.

## Entry 69 — 30 December 2026 — ours7 built: undo the 30 s hold, keep the example fix

**Why.** ours6 scored 0.351, against ours5's 0.378. ours6 made two changes, so we split them. ours7 keeps only the example fix (the coach's example programs show `CODE:`), and the 30 s hold is off.

**What it tells us:**
- If ours7 scores about 0.378 or better, the example fix is harmless and **the 30 s hold caused the drop**.
- If ours7 also scores about 0.35, the example fix is what hurt. A plausible way: coach replies that copy the label may now start more programs.

**What changed** (`tools/patch_looks_ours7.py`): it is ours6's code with one default flipped. `GGA_KEEPMIN` now defaults to `0`, and a print line was added. That's 2 lines different from ours6 in the agent cell.

**Mac checks:**
- All 21 code cells parse.
- Flag defaults: autopilot 0, missing-label fix 1, example fix 1, hold 0.
- Coach instructions: the `CODE:` example appears exactly as in ours6 (1× in the plain versions, 2× in the looks versions), and the 30 s sentence appears 0 times (ours6: 1× each).
- Churn test (1.5 min, a different program in every reply): 13 programs started and none held, the same as ours5. ours6 started 3 and held 10.

**Update: ours7 is on Kaggle, ready to submit.**
- Made "GGA looks + ours7" with Copy & edit of ours6, then imported the file. The first import dropped all inputs; a second import brought back all 5. Checked after a reload: RTX Pro 6000, internet off.
- The test save (Version 1, "ours7: example fix only, 30 s hold off") ran in 33 s. The log shows `ours6: examples show CODE: True | keep a running controller False` and the ours7 line. The agent loaded and `submission.parquet` was written, with no errors.
- It will be submitted after the daily limit resets (31 Dec, about 5:43am), as the user asked.

**Update: the repo now has an MIT licence.**
- Added `LICENSE` (MIT, "kaggle-gaming-agent contributors"), a licence badge and a License section in the README.
- Why MIT: the competition rules say winning solutions must be released under MIT, so we use it from the start. The base notebook (Apache 2.0) and the games are not in the repo, so their licences are untouched.

**Update: ours7 submitted (31 Dec, 5:44AM IST).**
- Submitted Version 1 ("ours7: example fix only, 30 s hold off"), file `submission.parquet`. The submissions page shows one new "GGA looks + ours7" entry, "Notebook Running". The score should come in about 7 hours.

## Entry 70 — 31 December 2026 — ours8 built: simple ready-made programs in the coach's prompt

**Idea.** Two of our own tests point the same way: **simple fixed programs beat clever ones.**
- 2048 (entry 66): the coach's fixed corner cycle (Down, Left, …, Up, never Right) scored 0.682. A "smart" program that guessed from the screen scored 0.248.
- Asteroid Capitalist (entry 61): "hold fire, aim one way" scored 0.200. Our dodge-and-aim autopilot scored 0.172, even when it knew the ship's true position.

**Checked first:** the coach's prompt *already* lists tactics for each kind of game in words (clickers, tower defence, 2048, shooters, …). So adding more words would change nothing. What's new in ours8 is **copyable code**.

**What ours8 changes** (`tools/patch_looks_ours8.py`, flag `GGA_RECIPES`, on by default; everything else is ours7):
- The controller part of the coach's prompt now says: start with the plainest program that keeps playing, and add one rule only when the score shows it's stuck.
- Two ready-made programs follow:
  1. **2048-like puzzles:** the exact corner cycle from the good 2048 run.
  2. **Shooters:** hold fire all the time and drift slowly up and down (or left and right).
- The prompt grows by about 800 characters (about 200 tokens).

**Checks on the Mac:**
- The agent cell differs from ours7 in 6 added lines, and all cells parse.
- The recipe text appears exactly once in all 4 coach prompts, before the `CODE: keep` line.
- With `GGA_RECIPES=0` the 4 prompts are identical to ours7's.
- Both programs compile with the agent's own controller checker. The shooter one sends valid `hold Space+ArrowUp` / `hold Space+ArrowDown` commands.
- New Mac rig config `recipe` (`tools/bench/mac_check_ours4.py`): a scripted coach sends the 2048 program from ours8's own prompt once, then `CODE: keep`.
  - On 2048 for 1.5 min it ran (`ctl_code 1`) and scored **0.084**, against **0.047** for the actor alone.
  - Its 9 "frozen screen" stops were game overs: the scripted coach never restarts the game, and the real one does.
  - A variant that taps Right after 4 still calls scored the same (0.079 vs 0.084 over 3 min), so we kept the plain cycle that the evidence supports.

**Not known yet:** whether the real coach copies these programs, and whether they help on the hidden games. The leaderboard judges that (repeats agree within about ±0.002).

**Plan:**
- Wait for ours7's score.
- If ours7 is about 0.378 or better, submit ours8 as built.
- If ours7 is about 0.35, set `GGA_EXFIX` to off in ours8 first, so the only change from ours5 is the recipes.

**Update: ours8 is on Kaggle, ready to submit.**
- Made "GGA looks + ours8" with Copy & edit of ours7, then imported the file. The rename dropped all inputs (known glitch); a second import brought back all 5. Checked after a reload: RTX Pro 6000, internet off.
- The test save (Version 1, "ours8: recipes (2048 cycle, hold fire)") waited about 25 min in the GPU queue, then ran in 34 s. The log shows `ours8: recipes in the coach prompt True` after the ours1–ours7 lines. The agent loaded and `submission.parquet` was written, with no errors.
- It will be submitted after the daily limit resets (1 Jan), once ours7's score decides whether `GGA_EXFIX` stays on.

**Update: ours7 scored 0.364.**
- In between: ours5 0.378, ours7 0.364, ours6 0.351. Identical code repeats agree within about 0.002, so both gaps are real.
- So **both ours6 changes hurt**, about equally. The example fix alone (the coach's example programs show `CODE:`) cost about 0.014, and the 30 s hold cost about 0.013 more.
- Lesson: even a "harmless" wording change in the coach's prompt moves the hidden score by more than 0.01. ours8 is also a prompt change, so it gets the same treatment: the leaderboard judges it against ours5.
- Next: switch the example fix off in ours8 (`GGA_EXFIX` default `0`), so ours8 = ours5 + the recipes only.

## Entry 71 — 31 December 2026 — Playbooks: model-free programs for whole game types

**Why change course.** Eight changes to the model agent all landed between 0.351 and 0.378. On unseen games we're at about 0.17 and the leader at about 0.45, a different kind of agent. The 28th-place team's "model-free pilot" for one-button flyers scored 0.97 where their model scored 0. So now we write expert programs ("playbooks") for common game types ourselves and test them on the Mac. They need no model, so the Mac scores them exactly, with no GPU and no daily limit.

**Key fact found:** a hidden game comes with its description and controls text, but no genre label (`gga/protocol.py`: `game_id, title and genre for the published sample games only`). Descriptions like "Vertical shoot-'em-up … Z or W fires" are enough to pick a playbook and its keys **from the text alone**, without changing the coach's prompt. Prompt edits cost us 0.014 twice.

**Built:**
- `tools/bench/mac_playbook.py GAME PLAYBOOK [minutes]` runs a playbook inside the real agent code (scripted coach and actor, no model). Each run gets its own copy of the game assets, so several can run at once.
- `tools/playbooks/shooter.py`:
  - Reads the fire key, the move keys, whether the mouse aims, the scroll direction and other action keys from the brief.
  - Keeps firing, drifts across the enemies' path and changes direction every 1.5 s.
  - Aims at a moving target (mouse-aim games) and taps the other action keys every 3 s.

**First results (Mac, raw points):**

| Game | Minutes | Actor alone | Shooter playbook | Model agent on Kaggle (10 min) |
|---|---|---|---|---|
| Zero Volt X | 10 | 300 (0.015) | **2,905 (0.145)** | 0.016–0.144, mean about 0.07 |
| Radius Raid | 3 | 260 | 585 (aim at nearest), 370 (aim from own ship), 320 (spray) | 0.02–0.07 |
| Asteroid (sample) | 3 | 1,180 | 1,300 (aim from own ship), 1,190 (spray), 1,020 (aim at nearest) | 0.14–0.25 |

The aim results differ by game and may be noise (Radius Raid is random). 10-minute runs are next.

## Entry 72 — 31 December 2026 — Better aim, the 2048 playbook, and ours9

**Shooter aim, 10-minute runs on the Mac:**

| Game | Aim at moving thing nearest centre | Aim from own ship | Aim at nearest **coloured** thing + back away | Model agent on Kaggle |
|---|---|---|---|---|
| Asteroid | 0.236 | 0.253 | **0.278** | ~0.19 |
| Radius Raid | 0.034 | 0.034 | **0.036** | ~0.04 |
| Zero Volt X | **0.145** (no aiming in this game) | | | ~0.07 |

- In Radius Raid the camera follows the ship, so the whole starfield "moves" and the first version aimed at stars and its own shots. Enemies are usually coloured, while the player, shots and stars are usually white or grey. So `targets()` finds coloured blobs that aren't part of the fixed HUD.
- Colour aiming is now the default.
- **Space Huggers (run-and-gun platformer): 0.006** with the shooter playbook, against 0.04–0.26 for the model. Platformers must not get it.

**Merge playbook (2048):** corner cycle plus Right-then-Left when the board is stuck. 0.373 in both 10-minute runs (the Mac game is deterministic), against the model agent's 0.25–0.68 (mean about 0.44). Not clearly better, so **not shipped**. It stays in `tools/playbooks/merge.py` for later.

**ours9** (`tools/patch_looks_ours9.py`) = ours5 (our best, 0.378) + the shooter playbook. **No prompt is changed**; the 4 coach prompts are byte-identical to ours5's.
- `pick_playbook(description, controls)` reads only the brief. On all 18 games we have, it picks `shooter` for Zero Volt X, Radius Raid and Asteroid, and none for the other 15, including the platformer, puzzles, cards, racing, tower defence and strategy.
- When a playbook is chosen, every coach reply that isn't about a menu starts, renews or resumes it. Menus, game-over and frozen screens go to the model as before.
- Games with no playbook play exactly as in ours5.
- **Bug found by the Mac check and fixed:** the coach's `CODE: none` stopped the playbook in every reply (27 restarts in 3 min; Zero Volt X 300 points). Now `CODE: none` leaves it running, and a playbook the coach's own code replaced is put back with its memory. Zero Volt X then made 1,675 points in 3 min with 1 start.

**ours9 end to end on the Mac** (real agent cell, scripted coach that says `CODE: none` every reply, 10 min):

| Game | ours9 | Standalone playbook runner | Model agent on Kaggle |
|---|---|---|---|
| Zero Volt X | 1,675 points in 3 min | 0.145 (10 min) | ~0.07 |
| Radius Raid | **0.069** | 0.036 | ~0.04 |
| Asteroid | 0.188 | 0.236–0.278 | ~0.19 |

- The playbook started once per game and was never stopped by the coach.
- Asteroid and Radius Raid swing a lot between runs (Asteroid 1,020–1,600 points across 6 runs), so only Zero Volt X is a clear win so far. On the other two the playbook is at least as good as the model.
- **Honest size of the gain:** if the 12 hidden public games hold 2–3 shooters and each gains about 0.05–0.1, the hidden mean rises by about 0.01–0.02, which is +0.01–0.015 public. That's not 0.40 by itself. Getting there needs more playbooks that clearly beat the model.
- Why ours9 is still the right next submission: games with no playbook play **exactly** as in ours5 (prompts identical, code path untouched). So any change from 0.378 comes from the shooter games in the hidden set. It's a clean test of the whole playbook idea on games we've never seen.

**Update: ours9 is on Kaggle, ready to submit.**
- Made "GGA looks + ours9" with Copy & edit of ours8, and renamed it *before* importing; the rename kept the inputs this time. The first import gave "Internal error" and dropped them; a second import restored all 5. Checked after a reload: RTX Pro 6000, internet off, pinned environment.
- The test save (Version 1, "ours9: ours5 + shooter playbook") ran in 29 s. The log shows the ours1, ours2, ours4 (autopilot False) and ours5 lines, then `ours9: playbooks True ['shooter']`, then "Loaded agent" and the `submission.parquet` placeholder, with no errors.
- It replaces ours8 as the next submission (after the daily reset, 1 Jan).

**Update: ours9 submitted (1 Jan, 9:27AM IST).**
- Submitted Version 1 ("ours9: ours5 + shooter playbook"), file `submission.parquet`. The first Submit click missed the button (the dialog had moved); a reload showed nothing submitted, so it was redone once. The submissions page now shows exactly one new "GGA looks + ours9" entry, "Notebook Running".
- How to read the score: every non-shooter game plays exactly as ours5 (0.378). So a rise means the shooter playbook helps on hidden games, and a drop means it hurts there.

**Update: ours9 scored 0.387, our best so far (1 Jan).**
- Up from ours5's 0.378. Repeats of the same code agree within about ±0.002, so +0.009 is a real gain, not luck.
- Every non-shooter game plays exactly as ours5, so the gain comes from the shooter playbook on the games it picked. It helps on hidden shooters, as the Mac tests suggested (Zero Volt X 0.145 vs about 0.07 for the model).
- In hidden-game terms: public ≈ 0.25 + 0.75 × hidden, so hidden went from about 0.17 to about 0.18.
- Lesson: a model-free program chosen from the description beat every prompt change we tried. Next: more playbooks for other game types, each checked on the Mac first.

## Entry 73 — 1 January 2027 — Platformer playbook: lost to the model, not shipped

After ours9's 0.387 we tried the next real-time genre, platformers, with `tools/playbooks/platformer.py`.
- **What it reads from the brief:** move keys, jump key (Space, a letter, or Up), fire key, and other action keys.
- **What it does:** runs one way holding fire and hops every second. When it has made no progress for 3 s (camera scroll or character movement), it tries long jumps. After 2 s more it turns round, and switches between staying on its floor, climbing and dropping.
- **Test:** Space Huggers, the only platformer we have, on the Mac, 10 min. The model scored 0.000–0.256 in 7 Kaggle runs, about 0.08 on average.

| Version | Change | Score |
|---|---|---|
| v1 | run, hop, fire, turn after 5 s stuck | 0.022 |
| v2 | + climb and drop when turning | 0.024 |
| v3 | stuck judged over 3 s (gunfire jitter had hidden it), sweep back and forth | 0.024 |

**Why it loses:** Space Huggers is not a "run to the right" platformer. You must kill all 23 aliens in a building with floors and ladders, then find the exit. Each version killed about 12 in the first 2 minutes, then wandered the empty hills. v2's video showed it standing at the map edge for 6 minutes (the stuck-check bug fixed in v3). To clear the level it would need to know where the enemies are, and that is game knowledge a blind program does not have.

**Decision:** not shipped. The file stays in the repo for later. One game is too little to tune on, and this one does not look like a typical platformer. Lesson: playbooks win where one simple reflex is the whole game (shooters: keep firing, keep moving). They lose where the game needs a route.

## Entry 74 — 1 January 2027 — Racing playbook: lost too, not shipped

Next genre: top-down racing, with `tools/playbooks/racing.py` tested on Canvas Cruiser (model about 0.28 on Kaggle; holding the throttle alone scored 0.132 in 1 minute on the Mac).
- **Idea:** the camera follows the car, so the car stays in the screen centre. The way the track slides gives the car's heading. Rays cast from the centre show where the grey road goes, and the car steers toward the longest stretch of road.
- **What we found while testing:**
  - The agent's built-in camera-scroll reading (`s.shift`) is too coarse on this game: zero most of the time, with occasional wrong jumps. The playbook got its own sub-pixel phase correlation instead (checked on a synthetic shift: exact to 0.01 px).
  - The controller only sees the game as a **228×142 picture**. On the road at speed the track slides 5–10 px per step, and the heading is clear. On grass the car crawls at about 1 px per step, the heading is noise, and the car circles.
  - The Mac test had two traps of its own. The stand-in actor held the throttle before the playbook started, so the car was already in the grass; fixed by making it wait. And the menu's background track scrolls, so the playbook "drove" on the menu, where the arrow keys change the menu settings.
- **Results** (2 min each): 0.071, 0.043, then 0.000 twice. In the last run the car went off at the first bend and spent two minutes on a grass strip beside the track.
- **Decision:** not shipped; the file stays for later.

**Two genres in a row lost (platformer, racing).** Both need to know where the player is facing or where to go. A blind program can't get that from a 228×142 picture. The shooter worked because it needs neither: firing all the time and drifting is already good play. The better next step is probably to widen and strengthen the one playbook that works, rather than a third new genre.

## Entry 75 — 1 January 2027 — Strengthening the shooter: a wider pick (ours10); dodging not settled

**1. Pick the shooter for more hidden shooters.** ours9 chose the shooter only when the description said shoot, blast or destroy enemies. A hidden shooter described as "survive waves of zombies", "defend against invaders", "bullet hell" or "twin-stick" would have been missed. `pick_playbook` now also recognises those words, plus lasers, dogfights, "gun down" and "kill/defeat enemies". The controls must still mention fire, shoot, a gun, a laser or a blaster. It **never** picks the shooter when the controls have a jump key, because a platformer got 0.006 with it.
- `tools/playbooks/tests/check_pick.py`: on all 18 real game briefs it picks exactly as ours9 (shooter for the same 3). On 11 made-up briefs it is right on all 11. The old picker caught only 1 of the 5 made-up shooters.
- The shooter also reads "descending", "invaders", "falling" and "bullet hell" as a vertical game. When the brief doesn't say where enemies come from, it drifts on both axes (before, only up and down, which does nothing for a cannon that only moves sideways).
- For the 3 known shooters it sends **exactly the same commands** as the submitted ours9 version (300 of 300 on the same inputs). Their scores can't change.

**2. Dodging: not settled, so not shipped.** A test switch `PB_DODGE=repel` moves away from all nearby coloured things at once (closer ones count more), instead of backing off the nearest one along one axis. 10-minute Mac runs:

| Game | current (nearest) | repel |
|---|---|---|
| Radius Raid | 0.034, 0.034, 0.036, 0.064 | 0.076, 0.051 |
| Asteroid | 0.278, 0.210 | 0.196, 0.198 |

Repel looks better on Radius Raid (+0.02) and worse on Asteroid (−0.05). The runs spread widely, so neither gain is clear. The default stays "nearest".

**3. ours10** (`tools/patch_looks_ours10.py`) = ours9 + the wider pick. Only 10 lines differ from ours9, and it compiles. End-to-end on the Mac with the real agent cell: it prints `ours10: wider shooter pick True`, the playbook starts (pb_start 1), with 0 errors. Zero Volt X got 720 points in 3 minutes against 1,675 for ours9 earlier. Since the commands are identical, that is run-to-run noise.

**What to expect:** the 3 known shooters are unchanged, so ours10 can only gain if the hidden set has shooters described in the new words. If it has none, the score should repeat 0.387 (±0.002).

**Update: ours10 is on Kaggle, ready to submit (1 Jan).**
- Made "GGA looks + ours10" with Copy & edit of ours9, renamed before importing. The first import again gave "Internal error" and dropped the inputs; a second import restored all 5. Checked after a reload: RTX Pro 6000, internet off, pinned environment (2026-10-22).
- The test save (Version 1, "ours10: ours9 + wider shooter pick") ran in 32 s. The log shows the ours1, ours2, ours4 (autopilot False), ours5 and ours9 lines, then `ours10: wider shooter pick True`, then "Loaded agent" and the `submission.parquet` placeholder, with no errors.
- Side effect to know about: Copy & edit automatically upvoted our own ours9 notebook ("Copied notebook upvoted").

**Update: ours10 submitted (2 Jan, about 8:00am IST).** Submitted Version 1 of "GGA looks + ours10" (file `submission.parquet`). The submissions page shows exactly one new "Notebook Running" entry. Before submitting, the leaderboard had ours9's 0.387 at rank 841 of 4,239, with about 20 other teams also on exactly 0.387. The top score had risen to 0.620 (from 0.588).

**Update: ours10 scored 0.366 (2 Jan). Worse than ours9's 0.387.**
- Repeats of identical code agree within ±0.002, so a drop of 0.021 is real, not noise.
- For the 3 known shooters ours10 sends exactly the same commands as ours9. The loss must come from the hidden games. At least one hidden game matched the new words and got the shooter playbook, which played it worse than the model did.
- A 0.021 public drop is about 0.028 on the hidden average. That is roughly a third of a game's score, lost on the 12 hidden public games.
- **Lesson:** a wider pick is a bet made blind, because we can't see the hidden games. The narrow pick was right: use the shooter only when the words clearly say "shoot enemies".
- No harm to the final standing: Kaggle keeps our best 2 (0.387 and 0.378). ours9 stays our best.
