# Generalist Gaming Agent

[![Kaggle competition](https://img.shields.io/badge/Kaggle-Generalist%20Gaming%20Agent-20BEFF?logo=kaggle&logoColor=white)](https://www.kaggle.com/competitions/generalist-gaming-agent)
![Best public score](https://img.shields.io/badge/best%20public%20score-0.387-3fb950)
![Python](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![Status](https://img.shields.io/badge/status-active-e3a53a)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

An agent that plays browser games it has never seen, built for Kaggle's [Generalist Gaming Agent](https://www.kaggle.com/competitions/generalist-gaming-agent) competition. It gets only the screen pixels and a short note about the controls. It must play each of 32 games for 10 minutes, fully offline, on a single GPU.

This repository holds our code, our tests and a detailed [learning journal](docs/JOURNAL.md) that records every experiment, including the ones that failed.

![32 games: 4 to practise on and 28 hidden](docs/media/hero.svg)

## Contents

- [Results](#results)
- [How the agent works](#how-the-agent-works)
- [How we test](#how-we-test)
- [Key findings](#key-findings)
- [Roadmap](#roadmap)
- [Repository layout](#repository-layout)
- [Getting started](#getting-started)
- [Acknowledgements](#acknowledgements)
- [License](#license)

## Results

![Public scores of our submissions](docs/media/history.svg)

| | |
|---|---|
| Best public score | **0.387** (ours9, 1 Jan 2027) |
| Leaderboard position | about rank 1,000 of 3,600+ teams (late Dec 2026) |
| Estimated score on unseen games | about **0.17** (top team: about 0.45) |
| Next | ours7, scheduled for 31 Dec 2026 |

**How to read the score.** Each game is scored from 0 (doing nothing) to 1 (a human baseline). The public board averages 16 games, 4 of which are sample games that everyone plays with ready-made scripts scoring about 1.0. So:

```
public score ≈ 0.25 + 0.75 × (average score on unseen games)
```

The private board, which decides the final ranking, has no sample games at all. **The score on unseen games is the number that matters.** Moving the public score from 0.387 to 0.40 means raising it from about 0.18 to 0.20.

## How the agent works

![How the current agent plays](docs/media/architecture.svg)

The current agent extends a public Kaggle design (see [Acknowledgements](#acknowledgements)). It has three parts that run at different speeds:

| Part | What it does | Runs every |
|---|---|---|
| **Actor** | Qwen3.8-Flash-Next (4-bit, served with SGLang on an RTX Pro 6000) looks at the newest frame and picks the next key press or click. | ~0.25 s |
| **Coach** | The same model, thinking longer in the background. It describes the screen, keeps notes on what works, names the objects to track, and writes a small Python controller. | 6–15 s |
| **Controller** | The coach's `def control(s)` program. It runs on every decision tick using objects found by a fast colour-and-shape tracker ("looks"), so it reacts faster than any model call. | 0.2 s |

The four sample games are played by public scripted solvers. All the work in this project goes into the unseen games.

### Our changes

Each change is a small patch script in [`tools/`](tools/), behind an on/off switch, applied to the public base notebook:

| Version | Change | Public score |
|---|---|---|
| Base | Public "looks" notebook (goodpjw2008, v27), unchanged | 0.374 / 0.372 |
| ours1 | Ask the coach again right after a scene change, and a parser fix for object names | 0.371 |
| ours2 | Sturdier object tracker: finds an object again by shape when its colour changes | 0.377 / 0.376 |
| ours3 | Release held keys when a controller reaches its target | tested only, no difference |
| ours4 | Model-free shooter autopilot | switched off, lost to "hold fire" in tests |
| ours5 | Run coach programs that are missing the `CODE:` label | 0.378 |
| ours6 | Example programs show the label, and a running program is kept for 30 s | 0.351 (hurt) |
| ours7 | ours5 + the example fix only, to find which ours6 change hurt | 0.364 (also hurt) |
| ours8 | ours7 plus two simple ready-made programs in the coach's prompt (2048-like puzzles, shooters) | built, not submitted |
| ours9 | ours5 + a built-in shooter program ("playbook") picked from the game's description; the model's prompt is unchanged | **0.387** |
| ours10 | ours9 + the shooter is picked for more ways of describing a shooter (waves, invaders, bullet hell, twin-stick...), never when there is a jump key | 0.366 |

## How we test

The public board allows **one submission a day**, so changes are screened before they're submitted:

1. **Mac harness**: [`tools/play.py`](tools/play.py) runs an agent in a real browser with the official game files. [`tools/bench/mac_check_ours4.py`](tools/bench/mac_check_ours4.py) runs the real agent code with a scripted stand-in for the model. These checks catch bugs without a GPU.
2. **Practice bench on Kaggle's GPU**: [`tools/patch_bench.py`](tools/patch_bench.py) turns any agent notebook into a test notebook. It plays 14 games for 10 minutes each (11 open-licence games from the [GGA Practice Pack](https://www.kaggle.com/datasets/teddybrown414/gga-practice-pack) plus 3 sample games) and writes per-game scores and decision logs.
3. **Leaderboard**: the final judge. Two runs of the same code have agreed within 0.002 for us, though other teams report larger swings.

A 14-game bench round still varies by about ±0.03, so the bench is used to catch breakage and understand mechanisms, not to rank close versions.

## Key findings

1. **Sample-game scripts make up a quarter of the public score.** Without them our first agents scored 0.10–0.15. The real contest is the unseen games.
2. **Model speed is the hard limit.** One model call takes about as long as the game's 0.2 s decision interval. Coach-written programs avoid this, because code reacts on every tick.
3. **A public notebook's title score is a best-of-many.** Copies of notebooks titled 0.41–0.43 scored 0.32–0.39, for us and for other teams.
4. **Simple fixed strategies can beat clever ones.** On 2048, a fixed "Down, Left" cycle scored 0.68; the coach's own "smart" program scored 0.25.
5. **Limiting the coach can backfire.** Keeping each program running for at least 30 s cut the score by 0.027.
6. **Count a problem before fixing it.** The logs showed which failures were common (programs replaced within 20 s: 68%) and which were rare (a clear stuck game: 1 of 28).

Details and evidence for each are in the [journal](docs/JOURNAL.md).

## Roadmap

- [x] Own baseline agents (random, instruction-reading, Gemma vision)
- [x] Move to the Qwen actor-plus-coach design and measure public baselines
- [x] Practice bench on 14 games with per-game logs
- [x] ours7: isolate the change that hurt ours6 (the example fix alone hurt)
- [x] ours8: simple ready-made programs for 2048-like puzzles and shooters (built, not submitted)
- [x] ours9: built-in shooter playbook, 0.387
- [x] Platformer and racing playbooks tried: both lost to the model, not shipped
- [x] ours10: wider shooter pick: 0.366, worse than ours9
- [ ] Choose two final submissions before the deadline

**Key dates:** entry and team merger deadline 22 Feb 2027; final submission deadline 1 Mar 2027.

## Repository layout

```
agents/          our own agents (random, brief-reading, Gemma vision) and helpers
docs/
  JOURNAL.md     every experiment, result and lesson, in order
  COMPETITION.md rules, scoring, limits and deadlines
  research/      design notes (start step, shooter autopilot, Blarglike)
  media/         README diagrams and recordings
kaggle/          notebooks for the early Gemma agents
tools/
  patch_looks_ours*.py   our changes, applied to the public base notebook
  patch_bench.py         builds the practice-bench notebook
  bench/                 Mac checks and bench helpers
  play.py                run an agent locally in a real browser
  make_diagrams.py       draws the diagrams on this page
```

Notebooks built from other people's code (the public base and our patched copies) are generated locally and kept out of git. The competition data is not included, because the rules don't allow sharing it.

## Getting started

**Requirements:** macOS or Linux, [uv](https://docs.astral.sh/uv/), and a Kaggle account that has joined the competition.

1. Download the [competition data](https://www.kaggle.com/competitions/generalist-gaming-agent/data) and unzip it into `data/`.
2. Install the tools:

   ```bash
   uv venv --python 3.12 .venv
   uv pip install --python .venv/bin/python playwright==1.60.0 pillow
   .venv/bin/playwright install chromium
   ```

3. Watch an agent play in a real browser window:

   ```bash
   .venv/bin/python tools/play.py --game asteroid_capitalist --agent agents/brief_agent.py --show
   ```

   The score, a video and a log of every decision are saved in `runs/`.

**Building the competition notebook:**

1. Save goodpjw2008's public notebook (version 27) as `kaggle/looks_v27_notebook.ipynb`.
2. Apply our changes:

   ```bash
   .venv/bin/python tools/patch_looks_ours5.py
   ```

3. Import `kaggle/looks_ours5_notebook.ipynb` into a Kaggle notebook with the same inputs as the original, an RTX Pro 6000 GPU and internet off. Then save a version and submit its `submission.parquet`.

## Project history

The first agents used no model at all. They taught us that just getting a game started is a big win:

| Asteroid Capitalist | Off Line |
|---|---|
| ![Agent 1 stuck on the menu while agent 2 flies and shoots](docs/media/asteroid.gif) | ![Agent 2 restarts after a crash while agent 1 stays on the game-over screen](docs/media/offline.gif) |
| Agent 2 reads "Click Play to start" and finds the button. | Agent 2 knows to press Space and try again. |

The full story, from the first random agent to the current version, is in the [journal](docs/JOURNAL.md).

## Acknowledgements

- **Base agent:** goodpjw2008's "GGA | Many Versions, No Clear Gain" notebook (version 27, Apache 2.0), which builds on ozertuu's "GGA Agent" and "SGLang Cache Builder" notebooks and the work of many others in the community.
- **Sample-game scripts:** huikang's public solvers.
- **Practice games:** the GGA Practice Pack by teddybrown414.
- **Early agents:** the host's [Gemma 4 starter notebook](https://www.kaggle.com/code/martynaplomecka/gga-starter-gemma-4-31b-on-transformers) (Apache 2.0).
- **Games:** all games belong to their creators and come from the competition's dataset.

This is an independent entry and is not affiliated with Kaggle or the competition host.

## License

Our code and docs are released under the [MIT License](LICENSE).

The parts we build on keep their own licences. The base agent notebook is Apache 2.0, and the games belong to their creators. Neither is stored in this repository: our patch scripts read your own downloaded copy of the base notebook and change it.
