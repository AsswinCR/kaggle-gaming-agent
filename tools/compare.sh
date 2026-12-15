#!/bin/zsh
# Play every fast practice game with several seeds per agent, then print a table.
#   tools/compare.sh <label> agents/a.py agents/b.py ...      (SEEDS="0 1 2" MINUTES=1 by default)
cd "$(dirname "$0")/.."
label=$1; shift
for seed in ${=SEEDS:-0 1 2}; do
  for agent in "$@"; do
    for game in off_line asteroid_capitalist blarglike; do
      done_runs=(runs/*_${label}-$(basename $agent .py)-s${seed}_${game}/result.json(N))
      (( ${#done_runs} )) && continue      # already finished: rerunning the script resumes it
      GGA_SEED=$seed caffeinate -i .venv/bin/python tools/play.py --game $game --agent $agent \
        --minutes ${MINUTES:-1} --name "${label}-$(basename $agent .py)-s$seed" 2>&1 | tail -1 &
      sleep 2                      # stagger the starts so run numbers do not collide
    done
    wait
  done
done
.venv/bin/python - "$label" <<'PY'
import collections, json, pathlib, sys
rows = collections.defaultdict(list)
for f in sorted(pathlib.Path("runs").glob(f"*_{sys.argv[1]}-*/result.json")):
    r = json.loads(f.read_text())
    rows[r["game"], pathlib.Path(r["agent"]).stem].append((r["raw_score"], r["normalized"]))
for (game, agent), v in sorted(rows.items()):
    print(f"{game:20} {agent:14} raw {[x[0] for x in v]}  mean normalized {sum(x[1] for x in v)/len(v):.4f}")
PY
