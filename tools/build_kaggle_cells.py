"""Build kaggle/agent3_cells.ipynb: the cells that go after the Gemma starter's "1. Setup" cell.

    .venv/bin/python tools/build_kaggle_cells.py

Our two source files are copied in unchanged, so the Mac and Kaggle always run the same code.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PLAY = '''# Plays each game with memory off (the starter's behaviour) and on, and reads the real score.
import os, sys
if not os.getenv("KAGGLE_IS_COMPETITION_RERUN"):
    if "/kaggle/working" not in sys.path:
        sys.path.insert(0, "/kaggle/working")
    import local_readers, vision_agent
    from pathlib import Path
    from statistics import median
    from gga.game import Game
    from gga.protocol import EpisodeEnded

    GAMES = ["asteroid_capitalist", "off_line", "blarglike"]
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
    else:
        print("WARNING: no model loaded, the stand-in is playing. Scores mean nothing.")

    local_readers.install()
    results = []
    for name in GAMES:
        for memory in (0, 6):
            out = Path(f"results/{name}_memory{memory}").resolve()
            out.mkdir(parents=True, exist_ok=True)
            os.environ["GGA_TRACE_DIR"] = str(out)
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
            raw = (game.reading or {}).get("best_value")
            results.append((name, memory, raw, game.get_score(), len(thought), median(thought), max(thought)))
            print(results[-1], flush=True)
    print(f"\\n{'game':22}{'memory':>7}{'raw':>8}{'0-1':>8}{'turns':>7}{'median s':>10}{'slowest s':>11}")
    for g, m, raw, score, n, med, slow in results:
        print(f"{g:22}{m:>7}{str(raw):>8}{score if score is not None else -1:>8.3f}{n:>7}{med:>10.2f}{slow:>11.2f}")
'''


def cell(kind, text):
    c = {"cell_type": kind, "metadata": {}, "source": text.splitlines(keepends=True)}
    return c | ({"outputs": [], "execution_count": None} if kind == "code" else {})


def main():
    cells = [cell("markdown", "# Agent 3 cells\nPut these after the Gemma starter's **1. Setup** cell, in place of its **2. The agent** and **3. Play** cells.")]
    for name in ("agents/vision_agent.py", "tools/local_readers.py"):
        cells.append(cell("code", f"%%writefile /kaggle/working/{Path(name).name}\n" + (ROOT / name).read_text()))
    cells.append(cell("code", PLAY))
    out = ROOT / "kaggle" / "agent3_cells.ipynb"
    out.write_text(json.dumps({"cells": cells, "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}}, "nbformat": 4, "nbformat_minor": 4}, indent=1))
    print("wrote", out)


if __name__ == "__main__":
    main()
