# Generalist Gaming Agent — Kaggle Competition

Competition page: https://www.kaggle.com/competitions/generalist-gaming-agent

## About this repo

We are building an agent for this competition step by step, and learning as we go. The [learning journal](docs/JOURNAL.md) records what we tried, what broke and what we learned. The rest of this README explains the competition.

| Path | What it is |
|---|---|
| [docs/JOURNAL.md](docs/JOURNAL.md) | Learning journal, one entry per session |
| [agents/first_agent.py](agents/first_agent.py) | Agent 1: random arrow keys |
| [agents/brief_agent.py](agents/brief_agent.py) | Agent 2: reads the game's instructions to start and restart |
| [agents/vision_agent.py](agents/vision_agent.py) | Agent 3: vision model with a memory of recent actions (not yet run with a real model) |
| [tools/play.py](tools/play.py) | Plays one practice game with scoring |
| [tools/compare.sh](tools/compare.sh) | Compares agents over several seeds |
| [kaggle/](kaggle/) | Cells to run agent 3 on Kaggle |

`data/` (the competition files) and `runs/` (recordings and logs) are not in the repo. The competition rules do not allow sharing the data with non-participants, so download it from Kaggle.

---

*Summary compiled on 2 December 2026 from the Overview, Data, Rules, Code, Models, Leaderboard and Discussion tabs. Leaderboard and notebook numbers are a snapshot from that day.*

## At a glance

| | |
|---|---|
| **Host** | GARC (Generalist Agent Research Collective); sponsor is The Trustees of Princeton University |
| **Type** | Research Code Competition (notebook submissions only) |
| **Task** | Build one offline agent that plays 32 real-time browser games, 28 of which it has never seen |
| **Total prize pool** | $50,000 |
| **Start date** | 23 November 2026 |
| **Entry and team merger deadline** | 22 February 2027 |
| **Final submission deadline** | 1 March 2027 (11:59 PM UTC) |
| **Team size** | Up to 5 |
| **Submissions** | 5 per day, 2 final selections |
| **Participation so far** | 5,210 entrants, 1,129 teams, 6,251 submissions |
| **Rules status** | Already accepted on this Kaggle account |

## The objective

Most AI agents only work in the one environment they were trained for, or in turn-based tasks that pause while the model thinks. This competition asks for the opposite: a single agent that can open an unfamiliar game, read a short brief, and play it in real time while the clock keeps running.

- **32 browser games across 10 genres** (platformers, shooters, puzzles, racing and others).
- Each game is played for **10 minutes of game time**.
- **4 sample games** ship with the dataset for practice. The other **28 are hidden** and have their own rules and physics.
- For hidden games the agent gets only screen pixels plus a brief describing the objective and controls. Only the four sample games expose their `game_id`, title and genre.
- The agent runs **fully offline** (no internet), using raw frames in and mouse/keyboard actions out.

The goal is the highest average score across the games, where 1.0 on a game means matching a human baseline.

## Scoring

Each game measures progress in its own terms (points, money, levels reached and so on). That value is mapped to a 0–1 range:

```
score = min(1, max(0, (value − floor) / (human − floor)))
```

- `floor` is what you get by doing nothing, so idling scores 0.
- `human` is the game's human baseline, which scores 1. Scores are capped at 1.

**Leaderboards**

- Every submission plays all 32 games.
- **Public leaderboard**: unweighted mean over 16 games, *including the four sample games*.
- **Private leaderboard**: unweighted mean over the other 16 games. This decides the final ranking, and it contains none of the sample games.
- Final rank uses the better private score of your (up to two) selected submissions.

**Run-to-run noise**: the games are deterministic, so variation comes from the agent (sampling, or reply latency changing). Resubmitting the same notebook typically moves the score by 0.001 to 0.01. That is the host's figure; teams resubmitting identical notebooks report about ±0.035 (see journal entry 4).

## Prizes

| Place | Prize |
|---|---|
| 1st | $16,000 |
| 2nd | $12,000 |
| 3rd | $9,000 |
| 4th | $7,000 |
| 5th | $6,000 |

The competition also awards Kaggle points and medals. Winners must release their solution under the MIT license, deliver training and inference code with documentation, and provide a reproducible write-up. Pretrained models or data with incompatible licenses are exempt from the MIT requirement.

## How the environment works

### Observation (what the agent sees)

| Field | Content |
|---|---|
| `obs.image` | JPEG of the current frame at the game's viewport size. Pixel coordinates are the action coordinates. |
| `obs.frames` | Frames since the previous decision point |
| `obs.history` | Up to 8 full-size earlier frames since your previous observation, evenly spread |
| `obs.info` | The brief (`description`, `controls`), `remaining_s`, `width`, `height` |
| `obs.last_action` | How your previous reply went, including the reason if it was refused |
| `obs.elapsed_s` | Time in the current game; when it drops back near 0 a new game has started |

`gga/protocol.py` in the dataset documents every field.

### Actions (what the agent can do)

`step()` returns `Action(tool=..., params={...})` using one of 11 tools:

| Tool | Effect |
|---|---|
| `click`, `move`, `drag`, `scroll` | Mouse at (x, y) |
| `press_key`, `hold_keys`, `key_down`, `key_up` | Keyboard |
| `wait` | Replace the running inputs, then idle for `duration_ms` |
| `sequence` | A timed program of up to 200 steps that runs while you think |
| `skip` | Change nothing |

Keys are printable characters or names such as `ArrowLeft`, `Space`, `Enter` (see `gga.protocol.NAMED_KEYS`). A refused action changes nothing.

### Timing (the hard part)

- The game runs at **20 FPS** with a **decision point every 4 frames (200 ms)**. It does **not** wait for the agent.
- A reply takes effect at the first decision point after it arrives. Slow replies land late but are never dropped.
- Every reply except `skip` replaces whatever inputs are still running. Reply `skip` to let a running `sequence` continue while the model thinks.

### Time limits

| Limit | Value |
|---|---|
| Notebook runtime (CPU or GPU) | 9 hours |
| Startup (installs, model server, `Agent.__init__`) | 15 minutes |
| Each decision | 90 seconds, otherwise that game ends with its best score so far |
| Exception in `step()` or unusable reply | Treated as `skip` |

### Hardware

An **NVIDIA RTX Pro 6000 (96 GB)** GPU is available for this competition. Internet access is disabled during the run. Freely and publicly available external data and pretrained models are allowed.

## The agent interface

Your notebook writes `/kaggle/working/agent.py` defining an `Agent` class:

```python
from gga.protocol import Action, Observation, ToolSpec

class Agent:
    def __init__(self):
        ...  # load your model here (runs once, before game 1)

    def step(self, obs: Observation, tools: list[ToolSpec]) -> Action:
        return Action(tool="click", params={"x": 320, "y": 240})
```

One instance plays all 32 games back to back, so reset per-game state when `obs.elapsed_s` drops back near 0.

## Dataset contents

725 files, 774 MB, MIT licensed.

| Path | What it is |
|---|---|
| `gga/` | The harness: agent interface (`gga.protocol`) and local play (`gga.game`) |
| `kaggle_evaluation/` | The inference server your notebook starts in order to submit |
| `assets/` | The four sample games |
| `kit/` | Offline installs for a notebook: Playwright with Chromium, and `compressed-tensors` for loading 4-bit weights |
| `games.json`, `assets.sha256`, `dataset_provenance.json` | Game metadata and integrity files |

## Current state of the competition

**Public leaderboard (top 5 of 1,129 teams)**

| Rank | Team | Score |
|---|---|---|
| 1 | Daniel Franzen | 0.588 |
| 2 | Majkel | 0.505 |
| 3 | Elias T.-H. Shieh | 0.494 |
| 4 | Android | 0.490 |
| 5 | Keith Tyser | 0.477 |

Most of the field between ranks 20 and 50 sits around 0.35 to 0.37, which is roughly where the best public notebooks land.

**Starter notebooks (pinned by the host)**

| Notebook | Public score |
|---|---|
| GGA Starter: Gemma 4 31B on Transformers (LLM-based agent) | 0.093 |
| GGA Starter: Drex Max Decision Model | 0.058 |

**Strongest public notebooks**: around 0.33 to 0.35, almost all built on a Qwen3.8 vision-language model with an "actor plus background coach" design (a fast actor replying on time, with a slower planner advising in the background). Examples: "Generalist Gaming Agent" (0.351), "GGA Qwen Coach CA2" (0.35), "GGA Agent | Qwen actor and background coach" (0.341).

**Models tab**: host-pinned Qwen3.8-27B-FP8 and Qwen 3 32B-FP8; participants mostly use quantised Qwen3.8-Flash-Next, Gemma 4 31B, and Drex Max.

**Discussion themes worth knowing**

- *Sample-game controllers*: many top public notebooks branch on `game_id` and run hand-written controllers for the four sample games. These can add up to 0.25 on the public score but contribute nothing to the private leaderboard. Participants believe this is allowed; the host has not ruled yet. Treat public scores as inflated by this.
- *Leaderboard noise*: several threads measure how many resubmissions are needed before a small gain is real.
- *Reply latency*: how fast the agent must answer is an active topic, because slow replies cost game time.
- Useful threads: "Play the public games here", "How to start: All harness engineering start with a tracer", "How fast a reply actually has to be".
- Official Discord: discord.gg/kaggle (not monitored by hosts; important questions go on the Kaggle forum).

## Key rules

- One Kaggle account per person; teams of up to 5; mergers allowed until 22 February 2027.
- 5 submissions per day; 2 final submissions.
- No private sharing of code or data outside your team. Sharing publicly on the Kaggle forum or notebooks is fine.
- External data and models are allowed if publicly available at no cost to all participants, or reasonably priced.
- No hand labelling or human prediction of the test data.
- Competition data is MIT licensed but should not be redistributed to non-participants.
- Must be 18 or older (or have parental consent forms), and not a resident of a sanctioned region.
- Ties are broken by earliest submission.

## Getting started

### 1. Account setup

1. Join the competition and accept the rules (already done on this account).
2. Verify your phone number on Kaggle if you have not, since it is required for GPU notebooks and submissions.

### 2. Get the data locally

```bash
pip install kaggle
```

```bash
kaggle competitions download -c generalist-gaming-agent
```

This needs a Kaggle API token in `~/.kaggle/kaggle.json` (create one under Kaggle account settings). Unzip the 774 MB archive into this folder.

### 3. Run a sample game locally

Requires Python 3.11 or newer. Local runs do not report a score.

```bash
pip install playwright==1.60.0 pillow
```

```bash
playwright install chromium
```

From the dataset root:

```bash
GGA_HEADLESS=1 python -m gga.game --game off_line --agent path/to/agent.py --minutes 1
```

### 4. Make a first submission

1. Open the Code tab and copy one of the two starter notebooks.
2. Attach the competition dataset plus any model weights or wheels you need (no internet at run time).
3. If using a model server (vLLM, llama.cpp), start it in the background on localhost. It counts toward the 15-minute startup.
4. Write the agent with `%%writefile /kaggle/working/agent.py`.
5. In the last cell, unconditionally:

   ```python
   from kaggle_evaluation.gga.gga_inference_server import GGAInferenceServer
   server = GGAInferenceServer()
   server.run()
   ```

6. Save & Run All, then click **Submit to Competition** in the version viewer.
7. The score appears after about **6 hours**, because Kaggle reruns the notebook against all 32 games.

### 5. Suggested plan

1. Read `gga/protocol.py` and play the four sample games by hand to understand the interface.
2. Build a tracer or logger first, so every observation, action and latency is recorded and replayable.
3. Reproduce a public Qwen "actor plus coach" notebook to get a baseline near 0.33.
4. Work on general play, not sample-game controllers: latency (use `sequence` and `skip` so inputs keep running while the model thinks), getting unstuck from repeated moves, using the brief, and learning the game within the 10 minutes.
5. Judge changes over several submissions, given noise of up to about ±0.035 and only 5 submissions per day.

## Not covered

- The Team and Submissions tabs are account-specific and were not summarised.
- Only the pinned thread and the sample-game controller thread were read in full; other discussion threads are summarised from their titles.
- Starter notebook code was not opened; only titles and scores were recorded.
