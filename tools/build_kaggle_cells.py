"""Build a complete notebook for one experiment, to import into Kaggle (File > Import notebook).

    .venv/bin/python tools/build_kaggle_cells.py memory    -> kaggle/agent3_notebook.ipynb
    .venv/bin/python tools/build_kaggle_cells.py motion    -> kaggle/motion_notebook.ipynb
    .venv/bin/python tools/build_kaggle_cells.py submit    -> kaggle/submit_notebook.ipynb (for a competition entry)
    .venv/bin/python tools/build_kaggle_cells.py submit-solvers -> kaggle/submit_solvers_notebook.ipynb
        (the same entry, with the public scripted solvers playing the four sample games)
    .venv/bin/python tools/build_kaggle_cells.py submit-start -> kaggle/submit_start_notebook.ipynb
        (the same entry as submit, with the start step on: GGA_START=1)
    .venv/bin/python tools/build_kaggle_cells.py submit-moves -> kaggle/submit_moves_notebook.ipynb
        (the same entry as submit, with the moves action on: GGA_MOVES=6)

It is the Gemma starter's setup cell (kaggle/starter_setup.py), then our agent and a scored
comparison of one switch off against on, with the other switch off. It does not submit anything. Our two source files are copied in unchanged, so the Mac and Kaggle always run the same code.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PLAY = '''# Plays each game from several starts (seeds), with @SWITCH@ off (the starter's behaviour) and on, and reads the real score.
import os, sys
if not os.getenv("KAGGLE_IS_COMPETITION_RERUN"):
    if "/kaggle/working" not in sys.path:
        sys.path.insert(0, "/kaggle/working")
    import json, local_readers, vision_agent
    from pathlib import Path
    from statistics import mean, median
    from gga.game import Game
    from gga.protocol import EpisodeEnded

    GAMES = ["asteroid_capitalist", "off_line", "blarglike"]
    SWITCH, VALUES = "@SWITCH@", @VALUES@        # the one setting that changes; 0 is off
    SEEDS = [0, 1, 2]
    PLAY_SECONDS = 60

    if "model" in globals():                       # Gemma, loaded by the starter's setup cell
        def ask(images, system, user, start):
            messages = [{"role": "system", "content": [{"type": "text", "text": system}]},
                        {"role": "user", "content": [{"type": "image"} for _ in images] + [{"type": "text", "text": user}]}]
            prompt = processor.apply_chat_template(messages, add_generation_prompt=True) + start
            inputs = processor(text=prompt, images=images, return_tensors="pt").to(model.device)
            reply = model.generate(**inputs, max_new_tokens=64, do_sample=False, prompt_lookup_num_tokens=20)
            return processor.decode(reply[0, inputs["input_ids"].shape[1]:], skip_special_tokens=True)
        vision_agent.set_model(ask)
    elif os.path.exists("/kaggle/input"):
        raise RuntimeError("Gemma is not loaded: run the setup cell first")
    else:
        print("WARNING: no model loaded, the stand-in is playing. Scores mean nothing.")

    local_readers.install()
    results = []
    for name in GAMES:
        for seed in SEEDS:
            for value in VALUES:
                out = Path(f"results/{name}_seed{seed}_{SWITCH}{value}").resolve()
                out.mkdir(parents=True, exist_ok=True)
                os.environ.update(GGA_TRACE_DIR=str(out), GGA_SEED=str(seed))
                vision_agent.MEMORY = vision_agent.MOTION = 0
                setattr(vision_agent, SWITCH.upper(), value)
                agent = vision_agent.Agent()
                game = Game(name, video_dir=str(out))
                game.initialize({"minutes": PLAY_SECONDS / 60})
                tools, thought = game.tools(), []
                while not game.is_terminal():
                    try:
                        obs = game.get_observation()
                    except EpisodeEnded:
                        break
                    action = agent.step(obs, tools)
                    thought.append(agent.thought_s)
                    game.handle_tool(action.tool, action.params)
                game.stop()
                results.append({"game": name, "seed": seed, SWITCH: value,
                                "raw": (game.reading or {}).get("best_value"), "score": game.get_score(),
                                "turns": len(thought), "median_s": round(median(thought), 2), "slowest_s": round(max(thought), 2)})
                print(results[-1], flush=True)
                Path("results/results.json").write_text(json.dumps(results, indent=1))   # kept if a later game fails
    print(f"\\n{'game':22}{SWITCH:>7}  {'raw score per seed':28}{'mean 0-1':>9}{'median s':>10}{'slowest s':>11}")
    for name in GAMES:
        for value in VALUES:
            rows = [x for x in results if (x["game"], x[SWITCH]) == (name, value)]
            print(f"{name:22}{value:>7}  {', '.join(str(x['raw']) for x in rows):28}{mean(x['score'] or 0 for x in rows):>9.3f}"
                  f"{median(x['median_s'] for x in rows):>10.2f}{max(x['slowest_s'] for x in rows):>11.2f}")
'''

# The starter's own Kaggle settings: competition data, Gemma 4 31B (4-bit), RTX Pro 6000, internet off.
META = {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
        "language_info": {"name": "python"},
        "kaggle": {"accelerator": "nvidiaRtxPro6000", "dockerImageVersionId": 31499, "isInternetEnabled": False,
                   "isGpuEnabled": True, "language": "python", "sourceType": "notebook",
                   "dataSources": [{"sourceType": "competition", "sourceId": 165501},
                                   {"sourceType": "modelInstanceVersion", "sourceId": 897258}]}}


# Plugs Gemma into our agent and hands the agent to the competition's server (the starter's step 4).
SUBMIT = '''import os, sys
os.environ.setdefault("GGA_TRACE_DIR", "/tmp/trace")   # the agent's notes go out of the way
if "/kaggle/working" not in sys.path:
    sys.path.insert(0, "/kaggle/working")
import vision_agent


def ask(images, system, user, start):
    messages = [{"role": "system", "content": [{"type": "text", "text": system}]},
                {"role": "user", "content": [{"type": "image"} for _ in images] + [{"type": "text", "text": user}]}]
    prompt = processor.apply_chat_template(messages, add_generation_prompt=True) + start
    inputs = processor(text=prompt, images=images, return_tensors="pt").to(model.device)
    reply = model.generate(**inputs, max_new_tokens=64, do_sample=False, prompt_lookup_num_tokens=20)
    return processor.decode(reply[0, inputs["input_ids"].shape[1]:], skip_special_tokens=True)


vision_agent.set_model(ask)
print("memory", vision_agent.MEMORY, "held", vision_agent.HELD, "motion", vision_agent.MOTION)
Agent = vision_agent.Agent

from kaggle_evaluation.gga.gga_inference_server import GGAInferenceServer
Path("/kaggle/working/agent.py").write_text("from __main__ import Agent\\n")  # the server loads the agent from this file
GGAInferenceServer().run()
'''


SOLVER_AGENT = '''# Sample games -> the public scripted solvers; every other game -> our agent 3 (defined above).
from solvers.dispatch import Agent as Dispatch

OurAgent = Agent


class Agent(Dispatch):
    def __init__(self):
        super().__init__(fallback=OurAgent())

import importlib
from solvers.dispatch import SOLVERS
for game, module in SOLVERS.items():   # a solver that fails to load would silently fall back to our agent
    importlib.import_module(module).Solver()
    print("solver ok:", game)
print("sample games: scripted solvers; other games:", OurAgent.__module__)
'''


def solver_cells():
    """The public solvers (huikang, "GGA Public Solver"), taken from our local copy of a public notebook."""
    source = ROOT / "kaggle/qwen_timing_notebook.ipynb"   # not in git: other authors' notebook
    texts = ["".join(c["source"]) for c in json.loads(source.read_text())["cells"]]
    files = [t for t in texts if t.startswith("%%writefile /kaggle/working/solvers/")]
    assert len(files) == 7, len(files)
    return [cell("code", "import os, sys\nos.makedirs('/kaggle/working/solvers', exist_ok=True)\n"
                         "sys.path.insert(0, '/kaggle/working')\n")] + [cell("code", t) for t in files]


def committed(path):
    """A file as it is in the last commit, so half-finished edits never reach Kaggle."""
    import subprocess
    return subprocess.run(["git", "show", f"HEAD:{path}"], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def submit_notebook(solvers=False, start=False, moves=False):
    cells = [cell("markdown", "# Agent 3: competition entry\n\nGemma 4 31B with our agent 3 (memory off, motion off, "
                  "told which keys are held down). Setup and serving come from the host's "
                  "[Gemma starter](https://www.kaggle.com/code/martynaplomecka/gga-starter-gemma-4-31b-on-transformers) (Apache 2.0)."),
             cell("code", (ROOT / "kaggle/starter_setup.py").read_text()),
             cell("code", "%%writefile /kaggle/working/vision_agent.py\n" + committed("agents/vision_agent.py")),
             cell("code", "%%writefile /kaggle/working/start_step.py\n" + committed("agents/start_step.py"))]
    if solvers:
        cells[0] = cell("markdown", "# Agent 3 + public sample-game solvers: competition entry\n\nGemma 4 31B with our agent 3 "
                        "(memory off, motion off, told which keys are held down) plays every game except the four sample games, "
                        "which go to the scripted solvers from huikang's [GGA Public Solver](https://www.kaggle.com/code/huikang/gga-public-solver), "
                        "as copied in [GGA Agent 0.429+](https://www.kaggle.com/code/ozertuu/gga-agent-0-429) version 22. Setup and serving "
                        "come from the host's [Gemma starter](https://www.kaggle.com/code/martynaplomecka/gga-starter-gemma-4-31b-on-transformers) (Apache 2.0).")
        cells += solver_cells()
        serve = SUBMIT.replace("Agent = vision_agent.Agent\n", "Agent = vision_agent.Agent\n" + SOLVER_AGENT)
    else:
        serve = SUBMIT
    if start:
        cells[0] = cell("markdown", "# Agent 3 + start step: competition entry\n\nGemma 4 31B with our agent 3 (memory off, motion off, "
                        "told which keys are held down) and our start step on (GGA_START=1): for the first seconds of a game it tries "
                        "Space, Enter and clicks without the model, until the game is running. Setup and serving come from the host's "
                        "[Gemma starter](https://www.kaggle.com/code/martynaplomecka/gga-starter-gemma-4-31b-on-transformers) (Apache 2.0).")
        serve = serve.replace("import vision_agent\n", 'os.environ["GGA_START"] = "1"           # the one change from our baseline entry\nimport vision_agent\n')
        serve = serve.replace('print("memory", vision_agent.MEMORY,',
                              'assert vision_agent.StartStep is not None, "start_step.py did not load"\nprint("start step", vision_agent.START_STEP, "memory", vision_agent.MEMORY,')
    if moves:
        cells[0] = cell("markdown", "# Agent 3 + moves: competition entry\n\nGemma 4 31B with our agent 3 (memory off, motion off, "
                        "told which keys are held down) and the moves action on (GGA_MOVES=6): the model may reply with up to 6 "
                        "key taps at once, played as one timed sequence, for games where one press is one step. Setup and serving "
                        "come from the host's [Gemma starter](https://www.kaggle.com/code/martynaplomecka/gga-starter-gemma-4-31b-on-transformers) (Apache 2.0).")
        serve = serve.replace("import vision_agent\n", 'os.environ["GGA_MOVES"] = "6"           # the one change from our baseline entry\nimport vision_agent\n')
        serve = serve.replace('print("memory", vision_agent.MEMORY,', 'print("moves", vision_agent.MOVES, "start step", vision_agent.START_STEP, "memory", vision_agent.MEMORY,')
    cells.append(cell("code", serve))
    out = ROOT / ("kaggle/submit_moves_notebook.ipynb" if moves else
                  "kaggle/submit_solvers_notebook.ipynb" if solvers else
                  "kaggle/submit_start_notebook.ipynb" if start else "kaggle/submit_notebook.ipynb")
    out.write_text(json.dumps({"cells": cells, "metadata": META, "nbformat": 4, "nbformat_minor": 4}, indent=1))
    print("wrote", out)


def cell(kind, text):
    c = {"cell_type": kind, "metadata": {}, "source": text.splitlines(keepends=True)}
    return c | ({"outputs": [], "execution_count": None} if kind == "code" else {})


EXPERIMENTS = {
    "memory": ("agent3_notebook.ipynb", (0, 6), "# Agent 3: does memory help?\nGemma 4 31B plays three games, "
               "with and without a memory of its last six actions."),
    "motion": ("motion_notebook.ipynb", (0, 0.4), "# Agent 3: does seeing movement help?\nGemma 4 31B plays three games, "
               "with one screenshot and with a second one from 0.4 seconds earlier."),
}


def main():
    if sys.argv[1:] == ["submit"]:
        return submit_notebook()
    if sys.argv[1:] == ["submit-solvers"]:
        return submit_notebook(solvers=True)
    if sys.argv[1:] == ["submit-start"]:
        return submit_notebook(start=True)
    if sys.argv[1:] == ["submit-moves"]:
        return submit_notebook(moves=True)
    if len(sys.argv) != 2 or sys.argv[1] not in EXPERIMENTS:
        sys.exit("usage: build_kaggle_cells.py " + "|".join([*EXPERIMENTS, "submit"]))
    switch = sys.argv[1]
    filename, values, title = EXPERIMENTS[switch]
    cells = [cell("markdown", title + "\n\n"
                  "Setup comes from the host's [Gemma starter](https://www.kaggle.com/code/martynaplomecka/gga-starter-gemma-4-31b-on-transformers) "
                  "(Apache 2.0). This notebook does not submit anything."),
             cell("code", (ROOT / "kaggle/starter_setup.py").read_text())]
    for name in ("agents/vision_agent.py", "agents/start_step.py", "tools/local_readers.py"):
        cells.append(cell("code", f"%%writefile /kaggle/working/{Path(name).name}\n" + (ROOT / name).read_text()))
    cells.append(cell("code", PLAY.replace("@SWITCH@", switch).replace("@VALUES@", str(values))))
    out = ROOT / "kaggle" / filename
    out.write_text(json.dumps({"cells": cells, "metadata": META, "nbformat": 4, "nbformat_minor": 4}, indent=1))
    print("wrote", out)


if __name__ == "__main__":
    main()
