"""Phase A: add our score tracker (agents/score_tracker.py) to the Qwen stack notebook.

    .venv/bin/python tools/patch_qwen_score.py      kaggle/qwen_solvers_notebook.ipynb -> kaggle/qwen_score_notebook.ipynb

The Qwen notebook is ozertuu's "GGA Agent 0.429+" v22 (Apache 2.0) with the sample-game solvers on. It is not in
git (it is other people's code); this script and the tracker are ours, so the change itself is recorded here.

The patch only ADDS information to prompts; it never takes control from the model (forum lesson: overrides and
restart detectors hurt). Switch: GGA_SCORE=0 in the notebook gives the unchanged agent, for paired tests.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "kaggle/qwen_solvers_notebook.ipynb"
OUT = ROOT / "kaggle/qwen_score_notebook.ipynb"
AGENT_CELL_START = "# From GGA: QwenFN agent by nihilisticneuralnet"


def replace_once(text: str, old: str, new: str) -> str:
    if text.count(old) != 1:
        sys.exit(f"patch anchor found {text.count(old)} times, expected 1:\n{old}")
    return text.replace(old, new)


def tracker_source() -> str:
    lines = (ROOT / "agents/score_tracker.py").read_text().splitlines(keepends=True)
    body = "".join(l for l in lines if not l.startswith("from __future__"))   # must be first in a cell
    return ("# ADDED BY US (kaggle_gaming_agent, Phase A): the score tracker, copied from agents/score_tracker.py\n"
            + body + "\n\nSCORE_TRACKER = os.environ.get('GGA_SCORE', '1') == '1'\n"
            "print('score tracker on:', SCORE_TRACKER)\n\n\n")


def patch_agent(code: str) -> str:
    code = replace_once(code, "class QwenAgent:\n", tracker_source() + "class QwenAgent:\n")
    code = replace_once(
        code, "        print('coach thinking so far:', COACH_STATS)\n",
        "        print('coach thinking so far:', COACH_STATS)\n"
        "        if getattr(self, 'tracker', None) is not None:               # ADDED BY US\n"
        "            print('score tracker:', self.tracker.summary())\n")
    code = replace_once(code, "        self.scores = deque(maxlen=6)\n",
                        "        self.scores = deque(maxlen=6)\n"
                        "        self.tracker = ScoreTracker()                                # ADDED BY US\n")
    code = replace_once(
        code, "        if sc and sc != '?':\n            self.scores.append((el, sc[:24]))\n",
        "        if sc and sc != '?':\n            self.scores.append((el, sc[:24]))\n"
        "        if SCORE_TRACKER:                                            # ADDED BY US\n"
        "            self.tracker.add(el, fields)\n")
    code = replace_once(
        code, "        text = [self._brief(info), self._time(info, el)]\n        if self.notes:\n",
        "        text = [self._brief(info), self._time(info, el)]\n"
        "        if SCORE_TRACKER and self.tracker.actor_line():              # ADDED BY US\n"
        "            text.append(self.tracker.actor_line())\n"
        "        if self.notes:\n")
    code = replace_once(
        code, "        if self.scores:\n            text.append('Score readings so far: '",
        "        if SCORE_TRACKER and self.tracker.history:                   # ADDED BY US\n"
        "            text.append(self.tracker.coach_line(el))\n"
        "        elif self.scores:\n            text.append('Score readings so far: '")
    return code


def main() -> None:
    nb = json.loads(SRC.read_text())
    cells = [c for c in nb["cells"] if c["cell_type"] == "code" and "class QwenAgent:" in "".join(c["source"])]
    if len(cells) != 1:
        sys.exit(f"expected one agent cell, found {len(cells)}")
    cell = cells[0]
    cell["source"] = patch_agent("".join(cell["source"])).splitlines(keepends=True)
    nb["cells"][0]["source"] = [
        "# Qwen stack + our score tracker (private copy)\n", "\n",
        "ozertuu's GGA Agent 0.429+ (version 22, Apache 2.0) with the public sample-game solvers, plus ONE change "
        "by us: a score tracker. It reads the coach's SCORE line as a number and tells the coach and the actor the "
        "score trend and which recent plans raised it. It only adds information to prompts. GGA_SCORE=0 turns it off."]
    OUT.write_text(json.dumps(nb, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
