"""Play one practice game locally, with scoring, and file the results in runs/.

    .venv/bin/python tools/play.py --game off_line --agent agents/first_agent.py --minutes 1 --name first_agent

Creates runs/<NNN>_<name>_<game>/ containing:
    result.json   the harness's result line plus the raw and normalized score
    trace/        whatever the agent writes (GGA_TRACE_DIR)
    video/        a .webm recording of the run

This is a thin wrapper around the harness's own `python -m gga.game`. It adds
three things: our local score readers, a numbered run folder, and the same
0-to-1 normalization the leaderboard uses.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RUNS = ROOT / "runs"


def next_run_dir(name: str, game: str) -> Path:
    RUNS.mkdir(exist_ok=True)
    numbers = [int(p.name[:3]) for p in RUNS.iterdir() if p.name[:3].isdigit()]
    return RUNS / f"{max(numbers, default=0) + 1:03d}_{name}_{game}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--game", required=True, help="off_line, asteroid_capitalist, blarglike or cavebots")
    ap.add_argument("--agent", required=True, help="path to an agent .py file")
    ap.add_argument("--minutes", default="1", help="game minutes to play (the real evaluation uses 10)")
    ap.add_argument("--name", default=None, help="label for the run folder (default: the agent's file name)")
    ap.add_argument("--show", action="store_true", help="show the browser window instead of running headless")
    args = ap.parse_args()

    agent = Path(args.agent).resolve()
    run_dir = next_run_dir(args.name or agent.stem, args.game)
    (run_dir / "trace").mkdir(parents=True)

    os.environ["GGA_TRACE_DIR"] = str(run_dir / "trace")
    if not args.show:
        os.environ["GGA_HEADLESS"] = "1"
    os.chdir(DATA)                       # the harness finds games.json and assets/ relative to here
    sys.path[:0] = [str(DATA), str(ROOT / "tools")]

    import local_readers
    local_readers.install()
    from gga import game as gga_game
    from gga.scoring import floor_of, normalize
    from gga.spec import load_games

    sys.argv = ["gga.game", "--game", args.game, "--agent", str(agent),
                "--minutes", args.minutes, "--video-dir", str(run_dir / "video")]
    out = io.StringIO()
    code = 0
    with contextlib.redirect_stdout(out):
        try:
            gga_game.main()
        except SystemExit as exc:        # the harness exits non-zero on action errors
            code = exc.code or 0
    lines = [line for line in out.getvalue().splitlines() if line.startswith("{")]
    if not lines:
        sys.exit(f"the harness printed no result (exit {code}):\n{out.getvalue()}")
    result = json.loads(lines[-1])

    # Raw score -> the leaderboard's 0-to-1 scale, using the human reference in games.json.
    scoring = load_games()[args.game].scoring or {}
    reading = result.get("reading") or {}
    raw = reading.get("best_value")
    result["raw_score"] = raw
    result["human_reference"] = scoring.get("reference")
    if raw is not None and scoring.get("reference") is not None:
        result["normalized"] = round(normalize(raw, scoring["reference"],
                                               scoring.get("direction", "maximize"), floor_of(scoring)), 4)
    else:
        result["normalized"] = None
    result["minutes"] = float(args.minutes)
    result["run_dir"] = str(run_dir)
    (run_dir / "result.json").write_text(json.dumps(result, indent=2))

    print(f"{run_dir.name}: raw score {raw} / human {scoring.get('reference')} "
          f"-> normalized {result['normalized']}  (status {result['status']}, {result['steps']} decisions)")
    sys.exit(code if isinstance(code, int) else 1)


if __name__ == "__main__":
    main()
