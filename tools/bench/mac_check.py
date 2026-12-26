"""Check the bench loop on the Mac: a trivial agent, short games, our local readers.

    .venv/bin/python tools/bench/mac_check.py [minutes]      (writes to runs/bench_mac_check/, not in git)
"""
import os
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
sys.path[:0] = [str(DATA), str(ROOT / "tools"), str(Path(__file__).parent)]
os.environ.setdefault("GGA_HEADLESS", "1")

import local_readers  # noqa: E402
local_readers.install()
import bench_core  # noqa: E402
from gga.protocol import Action  # noqa: E402


class PokeAgent:
    """Presses a random arrow key or space, or waits: enough to see scores move."""
    def step(self, obs, tools):
        if random.random() < 0.7:
            return Action("press_key", {"key": random.choice(["ArrowLeft", "ArrowRight", "ArrowUp", " "]),
                                        "hold_ms": 300})
        return Action("skip", {})


state = {}
minutes = float(sys.argv[1]) if len(sys.argv) > 1 else 0.5
rows = bench_core.run_bench(make_agent=PokeAgent, apply_config=lambda c: state.update(cfg=c),
                            games=["off_line", "blarglike"], configs=["a", "b"], minutes=minutes, rounds=1,
                            harness=DATA, out_dir=ROOT / "runs/bench_mac_check", video=False)
