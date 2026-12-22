"""Phase C: add our life log (agents/life_log.py) to the Qwen stack notebook. One change only.

    .venv/bin/python tools/patch_qwen_lifelog.py    kaggle/qwen_solvers_notebook.ipynb -> kaggle/qwen_lifelog_notebook.ipynb

Built on plain Qwen + scripts (NOT on the score tracker), so each change is measured against the same baseline.

The patch only ADDS text to the coach's prompt: no key presses, restarts, model calls or overrides. An entry is
saved when the coach is told about a full screen change: that change came after the last coach request was sent,
so the journal then holds only what the coach knew BEFORE it. Switch: GGA_LIFELOG=0 gives the unchanged agent.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "kaggle/qwen_solvers_notebook.ipynb"
OUT = ROOT / "kaggle/qwen_lifelog_notebook.ipynb"


def replace_once(text: str, old: str, new: str) -> str:
    if text.count(old) != 1:
        sys.exit(f"patch anchor found {text.count(old)} times, expected 1:\n{old}")
    return text.replace(old, new)


def lifelog_source() -> str:
    lines = (ROOT / "agents/life_log.py").read_text().splitlines(keepends=True)
    body = "".join(l for l in lines if not l.startswith("from __future__"))   # must be first in a cell
    return ("# ADDED BY US (kaggle_gaming_agent, Phase C): the life log, copied from agents/life_log.py\n"
            + body + "\n\nLIFE_LOG = os.environ.get('GGA_LIFELOG', '1') == '1'\n"
            "print('life log on:', LIFE_LOG)\n\n\n")


def patch_agent(code: str) -> str:
    code = replace_once(code, "class QwenAgent:\n", lifelog_source() + "class QwenAgent:\n")
    code = replace_once(code, "        self.journal = []\n",
                        "        self.journal = []\n"
                        "        self.lifelog = LifeLog()                                     # ADDED BY US\n")
    code = replace_once(
        code, "        if bb is not None and (self.plan_t is None or bb[2] > self.plan_t):\n",
        "        if bb is not None and (self.plan_t is None or bb[2] > self.plan_t):\n"
        "            if LIFE_LOG:                                             # ADDED BY US\n"
        "                self.lifelog.add(bb[2], self.journal)\n")
    code = replace_once(
        code, "        ages = ', '.join(f'{el - t:.0f} s ago' for t, _ in imgs[:-1])\n",
        "        if LIFE_LOG and self.lifelog.entries:                        # ADDED BY US\n"
        "            text.append(self.lifelog.text())\n"
        "        ages = ', '.join(f'{el - t:.0f} s ago' for t, _ in imgs[:-1])\n")
    return code


def main() -> None:
    nb = json.loads(SRC.read_text())
    cells = [c for c in nb["cells"] if c["cell_type"] == "code" and "class QwenAgent:" in "".join(c["source"])]
    if len(cells) != 1:
        sys.exit(f"expected one agent cell, found {len(cells)}")
    cell = cells[0]
    cell["source"] = patch_agent("".join(cell["source"])).splitlines(keepends=True)
    nb["cells"][0]["source"] = [
        "# Qwen stack + life log (private copy)\n", "\n",
        "ozertuu's GGA Agent 0.429+ (version 22, Apache 2.0) with the public sample-game solvers, plus ONE change "
        "by us: a life log. At each full screen change it keeps the coach's latest SCORE and LEARNED (6 entries a "
        "game) and shows them to the coach. It only adds text to the coach's prompt. GGA_LIFELOG=0 turns it off."]
    OUT.write_text(json.dumps(nb, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
