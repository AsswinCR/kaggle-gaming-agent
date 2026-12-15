"""Build kaggle/agent3_notebook.ipynb, a complete notebook to import into Kaggle (File > Import notebook).

    .venv/bin/python tools/build_kaggle_cells.py

It is the Gemma starter's setup cell (kaggle/starter_setup.py), then our agent and a scored
comparison of memory off against memory on. It does not submit anything. Our two source files are copied in unchanged, so the Mac and Kaggle always run the same code.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PLAY = '''# Plays each game from several starts (seeds), with memory off (the starter's behaviour) and on, and reads the real score.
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
    SEEDS = [0, 1, 2]
    PLAY_SECONDS = 60

    if "model" in globals():                       # Gemma, loaded by the starter's setup cell
        def ask(image, system, user, start):
            messages = [{"role": "system", "content": [{"type": "text", "text": system}]},
                        {"role": "user", "content": [{"type": "image"}, {"type": "text", "text": user}]}]
            prompt = processor.apply_chat_template(messages, add_generation_prompt=True) + start
            inputs = processor(text=prompt, images=[image], return_tensors="pt").to(model.device)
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
            for memory in (0, 6):
                out = Path(f"results/{name}_seed{seed}_memory{memory}").resolve()
                out.mkdir(parents=True, exist_ok=True)
                os.environ.update(GGA_TRACE_DIR=str(out), GGA_SEED=str(seed))
                vision_agent.MEMORY = memory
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
                results.append({"game": name, "seed": seed, "memory": memory,
                                "raw": (game.reading or {}).get("best_value"), "score": game.get_score(),
                                "turns": len(thought), "median_s": round(median(thought), 2), "slowest_s": round(max(thought), 2)})
                print(results[-1], flush=True)
                Path("results/results.json").write_text(json.dumps(results, indent=1))   # kept if a later game fails
    print(f"\\n{'game':22}{'memory':>7}  {'raw score per seed':28}{'mean 0-1':>9}{'median s':>10}{'slowest s':>11}")
    for name in GAMES:
        for memory in (0, 6):
            rows = [x for x in results if (x["game"], x["memory"]) == (name, memory)]
            print(f"{name:22}{memory:>7}  {', '.join(str(x['raw']) for x in rows):28}{mean(x['score'] or 0 for x in rows):>9.3f}"
                  f"{median(x['median_s'] for x in rows):>10.2f}{max(x['slowest_s'] for x in rows):>11.2f}")
'''

# The starter's own Kaggle settings: competition data, Gemma 4 31B (4-bit), RTX Pro 6000, internet off.
META = {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
        "language_info": {"name": "python"},
        "kaggle": {"accelerator": "nvidiaRtxPro6000", "dockerImageVersionId": 31499, "isInternetEnabled": False,
                   "isGpuEnabled": True, "language": "python", "sourceType": "notebook",
                   "dataSources": [{"sourceType": "competition", "sourceId": 165501},
                                   {"sourceType": "modelInstanceVersion", "sourceId": 897258}]}}


def cell(kind, text):
    c = {"cell_type": kind, "metadata": {}, "source": text.splitlines(keepends=True)}
    return c | ({"outputs": [], "execution_count": None} if kind == "code" else {})


def main():
    cells = [cell("markdown", "# Agent 3: does memory help?\nGemma 4 31B plays three games, with and without a memory of its last six actions.\n\n"
                  "Setup comes from the host's [Gemma starter](https://www.kaggle.com/code/martynaplomecka/gga-starter-gemma-4-31b-on-transformers) "
                  "(Apache 2.0). This notebook does not submit anything."),
             cell("code", (ROOT / "kaggle/starter_setup.py").read_text())]
    for name in ("agents/vision_agent.py", "tools/local_readers.py"):
        cells.append(cell("code", f"%%writefile /kaggle/working/{Path(name).name}\n" + (ROOT / name).read_text()))
    cells.append(cell("code", PLAY))
    out = ROOT / "kaggle" / "agent3_notebook.ipynb"
    out.write_text(json.dumps({"cells": cells, "metadata": META, "nbformat": 4, "nbformat_minor": 4}, indent=1))
    print("wrote", out)


if __name__ == "__main__":
    main()
