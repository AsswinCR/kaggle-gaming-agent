# Teaching an AI to play games it has never seen

![32 games: 4 to practise on and 28 hidden](docs/media/hero.svg)

You can open a game you've never played, press a few keys, and work it out. AI is still surprisingly bad at that.

This repo follows our attempt at Kaggle's [Generalist Gaming Agent](https://www.kaggle.com/competitions/generalist-gaming-agent) competition: **one agent, 32 browser games, 10 minutes each**. It sees only the screen and a short note about the controls. We're here to learn, so the mistakes are written down too.

## Watch it learn

**Asteroid Capitalist.** Agent 1 never finds the Play button. Agent 2 reads "Click Play to start" and goes hunting.

![Agent 1 stuck on the menu while agent 2 flies and shoots enemy ships](docs/media/asteroid.gif)

**Off Line.** Both agents crash quickly. Only agent 2 knows to press Space and try again.

![Agent 1 stays on the game-over screen while agent 2 restarts and plays again](docs/media/offline.gif)

<sub>Real recordings at double speed. Neither agent uses an AI model yet, and their moves are random.</sub>

## Where we are

![Agent 2 reaches 7.1, 2.5 and 0.1 percent of human level](docs/media/scores.svg)

There's a long way to go, which is the fun part.

| Agent | Its one new idea | Status |
|---|---|---|
| [1. Random keys](agents/first_agent.py) | Press things and see what happens | Done |
| [2. Reads the instructions](agents/brief_agent.py) | Find the start and restart keys in the game's own text | Done |
| [3. Sees and remembers](agents/vision_agent.py) | A vision model that is shown what its last few actions did | Built, first test waiting for a GPU |
| [3, with motion](agents/vision_agent.py) | Also show a screenshot from a moment earlier, so it can see what is moving | Built, not yet run with a real model |

## Why this is hard

![While the agent makes one decision, the game runs 25 frames](docs/media/clock.svg)

A bigger model sees more but reacts later. Most of the challenge is balancing the two.

## Three things that surprised us

1. **Starting the game was the biggest win.** Finding the Play button took Asteroid Capitalist from 0 to between 340 and 460 points, with moves that were still random.
2. **"The screen stopped moving" doesn't mean game over.** Our check took three attempts, and it still raises false alarms.
3. **Our agent's memory was wrong at first.** It was told that pressing Space "changed nothing", when Space had started the game. Screenshots are taken just before an action takes effect, so every result was matched to the wrong action.

The full story is in the **[learning journal](docs/JOURNAL.md)**.

## Try it yourself

You need a Mac or Linux machine, [uv](https://docs.astral.sh/uv/), and a Kaggle account that has joined the competition.

1. Download the [competition data](https://www.kaggle.com/competitions/generalist-gaming-agent/data) and unzip it into `data/`. We can't include it here, because the rules don't allow sharing it with non-participants.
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

## Find your way around

| Path | What's there |
|---|---|
| [docs/JOURNAL.md](docs/JOURNAL.md) | What we tried, what broke and what we learned |
| [docs/COMPETITION.md](docs/COMPETITION.md) | Rules, scoring, prizes and deadlines |
| [agents/](agents/) | The agents |
| [tools/](tools/) | Play, score and compare agents, and make the pictures on this page |
| [kaggle/](kaggle/) | The notebooks that test agent 3 on Kaggle's GPU |

## Credits

The games belong to their creators and come from the competition's dataset. Agent 3 builds on the host's [Gemma 4 starter notebook](https://www.kaggle.com/code/martynaplomecka/gga-starter-gemma-4-31b-on-transformers) (Apache 2.0).
