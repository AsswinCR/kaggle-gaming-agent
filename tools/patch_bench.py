"""Build the private test-bench notebook from ours2: it plays sample games on Kaggle's GPU and scores them.

    .venv/bin/python tools/patch_bench.py         kaggle/looks_ours2_notebook.ipynb -> kaggle/bench_notebook.ipynb
    .venv/bin/python tools/patch_bench.py ours3   kaggle/looks_ours3_notebook.ipynb -> kaggle/bench_ours3_notebook.ipynb
    .venv/bin/python tools/patch_bench.py speed   kaggle/looks_ours3_notebook.ipynb -> kaggle/bench_speed_notebook.ipynb
    .venv/bin/python tools/patch_bench.py picture kaggle/looks_ours3_notebook.ipynb -> kaggle/bench_picture_notebook.ipynb
    .venv/bin/python tools/patch_bench.py practice kaggle/looks_ours2_notebook.ipynb -> kaggle/bench_practice_notebook.ipynb
    .venv/bin/python tools/patch_bench.py diag    kaggle/looks_ours4_notebook.ipynb -> kaggle/bench_diag_notebook.ipynb
    .venv/bin/python tools/patch_bench.py ours5   kaggle/looks_ours5_notebook.ipynb -> kaggle/bench_ours5_notebook.ipynb

Why: 1 leaderboard submission a day and a run-to-run spread of about 0.02 make small gains unmeasurable.
Scored runs don't use the weekly GPU quota, so plain "Save Version" runs are free capacity for testing.

What the bench notebook does (it is NEVER submitted; it writes no submission.parquet):
  * starts the model server in the commit run (FULL_COMMIT = True, the notebook's own switch);
  * instead of serving, plays BENCH_GAMES for BENCH_MINUTES each with the GENERIC agent (start step + Qwen,
    no scripted solvers), in-process, through the harness's own Game class (tools/bench/bench_core.py);
  * plays every game under every config in BENCH_CONFIGS, order flipped game to game, on the same machine;
  * scores with our local readers (tools/local_readers.py: off_line, asteroid_capitalist, blarglike);
  * writes /kaggle/working/bench/bench_results.jsonl, bench_summary.txt and a video per game.

Configs switch our flag-gated changes at run time between games: base = v27 behaviour, ours2 = all on.
The ours3 bench compares ours2 with ours3 (only the steering fix differs) on the two games where steering matters
and our readers can score: Off Line and Asteroid, 3 rounds, no video.
The speed bench (ours2 behaviour) compares the actor's reply pad ACT_SECONDS 0.25 s (as shipped) with 0.12 s, and
times every step: "raw" is QwenAgent's own time before its pad sleep, per mode (act, ctl, turn, ...), so we can see
how many replies could catch the next decision point (about 130 ms).
The picture bench (same timing code) shrinks only the ACTOR's screenshot (IMG_SIDE 1024 as shipped -> 640 -> 448;
the coach's pictures stay as they are) and times each actor model call with its output length and picture count,
to see whether a smaller picture brings the actor under ~130 ms. Pad 0.12 s for all, so steps reflect the speed.
Coordinates are on a 0-999 grid, so a smaller picture does not change where clicks land.
The practice bench plays ours2 once on 14 games: the 11 working games of the GGA Practice Pack (Kaggle dataset
teddybrown414/gga-practice-pack, attached as a 6th input; tools/bench/practice_setup.py adds them, brief only, like
the hidden games) and the 3 sample games our readers score. It shows which kinds of games ours2 scores 0 on.
The diag bench plays ours4 with the autopilot OFF (= ours2 + counters) once on the 3 practice games that scored ~0
(radius_raid, zero_volt_x, space_huggers) and Asteroid, with video, and writes every coach reply and controller
event per game to /kaggle/working/bench/diag/: how often the coach writes a controller and why it stops.
The ours5 bench plays ours5 twice on the same 14 games as the practice bench, with the diag logs. ours5 differs from
ours2 only where the coach writes code without the CODE: label (counter code_nolabel), so the logs show which games
the fix touched; compare with the practice bench's ours2 run (journal entry 57).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VARIANTS = {
    'ours2': dict(src="kaggle/looks_ours2_notebook.ipynb", out="kaggle/bench_notebook.ipynb", from_="ours2",
                  games="['off_line', 'asteroid_capitalist', 'blarglike']", rounds=1, video=True, configs="""
    'base':  dict(OURS_REPLAN=False, OURS_OBJ_FIX=False, Looks=_LOOKS_V27),
    'ours2': dict(OURS_REPLAN=True,  OURS_OBJ_FIX=True,  Looks=LooksFix),
"""),
    'ours3': dict(src="kaggle/looks_ours3_notebook.ipynb", out="kaggle/bench_ours3_notebook.ipynb", from_="ours3",
                  games="['off_line', 'asteroid_capitalist']", rounds=3, video=False, configs="""
    'ours2': dict(OURS_REPLAN=True, OURS_OBJ_FIX=True, Looks=LooksFix, OURS_STEERFIX=False),
    'ours3': dict(OURS_REPLAN=True, OURS_OBJ_FIX=True, Looks=LooksFix, OURS_STEERFIX=True),
"""),
    'speed': dict(src="kaggle/looks_ours3_notebook.ipynb", out="kaggle/bench_speed_notebook.ipynb", from_="ours3",
                  games="['off_line', 'asteroid_capitalist']", rounds=1, video=False, speed=True, configs="""
    'pad25': dict(OURS_REPLAN=True, OURS_OBJ_FIX=True, Looks=LooksFix, OURS_STEERFIX=False, ACT_PAD=0.25),
    'pad12': dict(OURS_REPLAN=True, OURS_OBJ_FIX=True, Looks=LooksFix, OURS_STEERFIX=False, ACT_PAD=0.12),
"""),
    'picture': dict(src="kaggle/looks_ours3_notebook.ipynb", out="kaggle/bench_picture_notebook.ipynb", from_="ours3",
                    games="['off_line', 'asteroid_capitalist']", rounds=1, video=False, speed=True, sized=True,
                    configs="""
    'side1024': dict(OURS_REPLAN=True, OURS_OBJ_FIX=True, Looks=LooksFix, OURS_STEERFIX=False, ACT_PAD=0.12, ACTOR_SIDE=1024),
    'side640':  dict(OURS_REPLAN=True, OURS_OBJ_FIX=True, Looks=LooksFix, OURS_STEERFIX=False, ACT_PAD=0.12, ACTOR_SIDE=640),
    'side448':  dict(OURS_REPLAN=True, OURS_OBJ_FIX=True, Looks=LooksFix, OURS_STEERFIX=False, ACT_PAD=0.12, ACTOR_SIDE=448),
"""),
    'practice': dict(src="kaggle/looks_ours2_notebook.ipynb", out="kaggle/bench_practice_notebook.ipynb", from_="ours2",
                     games=("['g2048', 'black_hole_square', 'radius_raid', 'zero_volt_x', 'space_huggers', 'elematter',\n"
                            "               'canvas_td', 'progress_knight', 'klondike', 'canvas_cruiser', 'puttlab',\n"
                            "               'off_line', 'asteroid_capitalist', 'blarglike']"),
                     rounds=1, video=False, practice=True, configs="""
    'ours2': dict(OURS_REPLAN=True, OURS_OBJ_FIX=True, Looks=LooksFix),
"""),
    'diag': dict(src="kaggle/looks_ours4_notebook.ipynb", out="kaggle/bench_diag_notebook.ipynb", from_="ours4",
                 games="['radius_raid', 'zero_volt_x', 'space_huggers', 'asteroid_capitalist']",
                 rounds=1, video=True, practice=True, diag=True, configs="""
    'ours2': dict(OURS_REPLAN=True, OURS_OBJ_FIX=True, Looks=LooksFix, OURS_AUTOPILOT=False),
"""),
    'ours5': dict(src="kaggle/looks_ours5_notebook.ipynb", out="kaggle/bench_ours5_notebook.ipynb", from_="ours5",
                  games=("['g2048', 'black_hole_square', 'radius_raid', 'zero_volt_x', 'space_huggers', 'elematter',\n"
                         "               'canvas_td', 'progress_knight', 'klondike', 'canvas_cruiser', 'puttlab',\n"
                         "               'off_line', 'asteroid_capitalist', 'blarglike']"),
                  rounds=2, video=False, practice=True, diag=True, configs="""
    'ours5': dict(OURS_REPLAN=True, OURS_OBJ_FIX=True, Looks=LooksFix, OURS_AUTOPILOT=False, OURS_CODEFIX=True),
"""),
}

DIAG = """
# ADDED BY US: diagnosis bench. Logs, per game, every coach reply, the controller events (start / stop / reject with
# the code), controller calls and errors, and the change in OURS_STATS: /kaggle/working/bench/diag/NN_game.txt,
# plus a short summary in the log. ours4 counters: ctl_code (coach controllers started), stop_* (why they stopped).
import os as _os, collections as _col
_os.makedirs('/kaggle/working/bench/diag', exist_ok=True)
DIAG = {'replies': [], 'calls': 0, 'errors': 0, 'n': 0, 'label': None, 'stats0': dict(OURS_STATS), 'agent': None}
_diag_read0, _diag_call0 = QwenAgent._read_advice, Controller.call


def _diag_read(self, out, el, **k):
    DIAG['replies'].append((round(float(el), 1), out))
    return _diag_read0(self, out, el, **k)


def _diag_call(self, *a, **k):
    r = _diag_call0(self, *a, **k)
    DIAG['calls'] += 1
    DIAG['errors'] += bool(r[1])
    return r


QwenAgent._read_advice, Controller.call = _diag_read, _diag_call


def _diag_make():
    DIAG['agent'] = StartStepAgent()
    return DIAG['agent']


def _diag_dump():
    if DIAG['label'] is None:
        return
    q = getattr(DIAG['agent'], 'gemma', None)
    ev = list(getattr(q, 'ctl_events', []) or [])
    d = {k: v - DIAG['stats0'].get(k, 0) for k, v in OURS_STATS.items()
         if isinstance(v, (int, float)) and v != DIAG['stats0'].get(k, 0)}
    code = sum('def control' in r for _, r in DIAG['replies'])
    shooter = sum(bool(re.search(r'(?im)^[ \\t*#]*SHOOTER', r)) for _, r in DIAG['replies'])
    modes = _col.Counter(re.sub(r'[^a-z]', '', (re.search(r'(?im)^[ \\t*#]*MODE[ \\t*]*:(.*)$', r) or [None, '?'])[1].lower())[:6]
                         for _, r in DIAG['replies'])
    stops = _col.Counter(e.split(': ', 1)[-1].split('\\n')[0][:40] for e in ev if e.startswith('stop'))
    print(f"diag {DIAG['label']}: coach replies {len(DIAG['replies'])}, with controller code {code}, "
          f"controller calls {DIAG['calls']} (errors {DIAG['errors']}), starts {sum(e.startswith('start') for e in ev)}, "
          f"rejects {sum(e.startswith('reject') for e in ev)}, stops {dict(stops)}, modes {dict(modes)}, "
          f"shooter lines {shooter}, stats {d}", flush=True)
    with open(f"/kaggle/working/bench/diag/{DIAG['n']:02d}_{DIAG['label']}.txt", 'w') as f:
        f.write(f"stats {d}\\ncontroller calls {DIAG['calls']} errors {DIAG['errors']}\\n\\n== controller events ==\\n")
        f.write('\\n---\\n'.join(ev))
        f.write('\\n\\n== coach replies ==\\n')
        for el, r in DIAG['replies']:
            f.write(f'\\n--- {el}s ---\\n{r}\\n')
    DIAG.update(replies=[], calls=0, errors=0, stats0=dict(OURS_STATS), label=None)
"""

DIAG_APPLY = """    if 'DIAG' in globals():                    # diagnosis bench: write up the game just played
        _diag_dump()
        DIAG['n'] += 1
        DIAG['label'] = f"{BENCH_GAMES[(DIAG['n'] - 1) % len(BENCH_GAMES)]}_{name}"
"""

SIZED = """
# ADDED BY US: picture bench. Only the actor's screenshot is resized (the coach builds its pictures while the
# agent's mode is still '?', which TimedAgent sets before every step), and every actor model call is timed.
ACTOR_SIDE, ACTLOG = 1024, []


class SizedQwen(QwenAgent):
    def _view(self, frame):
        global IMG_SIDE
        if self.mode != 'act' or ACTOR_SIDE == IMG_SIDE:
            return super()._view(frame)
        old, IMG_SIDE = IMG_SIDE, ACTOR_SIDE
        try:
            return super()._view(frame)
        finally:
            IMG_SIDE = old


MODEL_AGENT = SizedQwen          # StartStepAgent builds its model slot from this name
_ours_generate = MANAGER.generate


def _timed_generate(system, *a, **k):
    t = time.monotonic()
    out = _ours_generate(system, *a, **k)
    if system == SYSTEM_ACT:
        imgs = a[0] if a else []
        ACTLOG.append((time.monotonic() - t, len(out or ''), len(imgs), max(imgs[0].size) if imgs else 0))
    return out


MANAGER.generate = _timed_generate


def _actor_report():
    if not ACTLOG:
        return
    q = lambda v, p: sorted(v)[min(len(v) - 1, int(p * len(v)))]
    t = [x[0] for x in ACTLOG]
    print(f'  actor calls n={len(t)} side {q([x[3] for x in ACTLOG], .5)} | model s med {q(t, .5):.3f} p90 {q(t, .9):.3f} '
          f'| under 0.13s {sum(x < 0.13 for x in t) / len(t):.0%} | chars med {q([x[1] for x in ACTLOG], .5)}', flush=True)
    for label, part in (('1 pic', [x for x in ACTLOG if x[2] == 1]), ('2 pics', [x for x in ACTLOG if x[2] > 1]),
                        ('<=12 chars', [x for x in ACTLOG if x[1] <= 12]), ('>12 chars', [x for x in ACTLOG if x[1] > 12])):
        if part:
            print(f'    {label:<10} n={len(part):4d} model s med {q([x[0] for x in part], .5):.3f}', flush=True)
    ACTLOG.clear()
"""

SPEED = """
# ADDED BY US: speed test. Times every step; raw = QwenAgent's own time before its pad sleep.
SPEED, _SPEED_LAST = {}, [None]


def _speed_report():
    if not SPEED:
        return
    q = lambda a, p: a[min(len(a) - 1, int(p * len(a)))]
    print(f'speed {_SPEED_LAST[0]}: {sum(len(v) for v in SPEED.values())} steps', flush=True)
    for m, v in sorted(SPEED.items(), key=lambda kv: -len(kv[1])):
        raw, out = sorted(x[0] for x in v), sorted(x[1] for x in v)
        fast = sum(1 for x in raw if x < 0.13) / len(raw)
        print(f'  {m:<10} n={len(v):5d} raw med {q(raw, .5):.3f} p90 {q(raw, .9):.3f} max {raw[-1]:.3f} | '
              f'under 0.13s {fast:.0%} | outer med {q(out, .5):.3f} p90 {q(out, .9):.3f}', flush=True)
    SPEED.clear()


class TimedAgent(StartStepAgent):
    def step(self, obs, tools):
        g = self.gemma
        g.thought_s, g.mode = None, '?'
        t0 = time.monotonic()
        a = super().step(obs, tools)
        outer = time.monotonic() - t0
        raw = g.thought_s
        mode = 'start' if raw is None else (g.mode or '?')
        SPEED.setdefault(mode, []).append((outer if raw is None else raw, outer))
        return a
"""

SPEED_APPLY = """    if 'SPEED' in globals():                   # speed bench: report the game just played, set the actor pad
        _speed_report()
        if 'ACTLOG' in globals():
            _actor_report()
            globals()['ACTOR_SIDE'] = BENCH_CONFIGS[name]['ACTOR_SIDE']
            print('actor picture side =', ACTOR_SIDE, flush=True)
        _SPEED_LAST[0] = name
        MANAGER.timing['ACT_SECONDS'] = BENCH_CONFIGS[name]['ACT_PAD']
        print('actor pad ACT_SECONDS =', MANAGER.timing['ACT_SECONDS'], flush=True)
"""


def code_cell(src: str) -> dict:
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [],
            "source": src.splitlines(keepends=True)}


SETTINGS = """# ADDED BY US (kaggle_gaming_agent): TEST BENCH settings. This notebook is never submitted.
BENCH_GAMES = {games}   # sample games our readers can score
BENCH_MINUTES = 10                                               # as in the evaluation
BENCH_ROUNDS = {rounds}                                                 # each round plays every game under every config
BENCH_VIDEO = {video}
print('TEST BENCH notebook:', BENCH_GAMES, BENCH_MINUTES, 'min x', BENCH_ROUNDS, 'round(s)')
"""

BENCH = """# ADDED BY US (kaggle_gaming_agent): play the bench instead of serving. See tools/patch_bench.py.
import sys, time
sys.path.insert(0, '/kaggle/working/bench')
if chromium.wait():
    print('warning: Chromium install returned an error')
_ok = MANAGER.wait_until(25 * 60)
print(f'model ready={_ok} at {time.time() - NOTEBOOK_START_TIME:.0f}s, state={MANAGER.state}', flush=True)
if not _ok:
    raise RuntimeError('the model server never became ready: no bench')

import local_readers
local_readers.install()
import bench_core
__PRACTICE__
_LOOKS_V27 = LooksFix.__bases__[0]           # the v27 Looks class that ours2's LooksFix extends
BENCH_CONFIGS = {__CONFIGS__}
__SPEED____SIZED____DIAG__

def _apply(name):
__DIAG_APPLY__    globals().update(BENCH_CONFIGS[name])      # read at run time: Looks() is made fresh for every game
    if 'ours_use_steer_prompt' in globals():   # ours3: the coach prompt is picked by the flag
        ours_use_steer_prompt(OURS_STEERFIX)
__SPEED_APPLY__    print(f'config {name}:', {k: getattr(v, '__name__', v) for k, v in BENCH_CONFIGS[name].items()}, flush=True)


BENCH_ROWS = bench_core.run_bench(make_agent=__AGENT__, apply_config=_apply, games=BENCH_GAMES,
                                  configs=list(BENCH_CONFIGS), minutes=BENCH_MINUTES, rounds=BENCH_ROUNDS,
                                  harness=harness, out_dir='/kaggle/working/bench', video=BENCH_VIDEO)
__SPEED_END____DIAG_END__print(f'bench done at {time.time() - NOTEBOOK_START_TIME:.0f}s')
"""


PRACTICE = """# ADDED BY US: the GGA Practice Pack's games (see tools/bench/practice_setup.py)
import practice_setup
PRACTICE_ROWS = practice_setup.setup(harness, practice_setup.find_pack())
"""


def replace_once(text: str, old: str, new: str) -> str:
    if text.count(old) != 1:
        sys.exit(f"patch anchor found {text.count(old)} times, expected 1:\n{old}")
    return text.replace(old, new)


def main() -> None:
    name = sys.argv[1] if len(sys.argv) > 1 else 'ours2'
    v = VARIANTS[name]
    SRC, OUT = ROOT / v['src'], ROOT / v['out']
    nb = json.loads(SRC.read_text())
    cells = nb["cells"]
    src = lambda c: "".join(c["source"])

    # 1. start the model server in this (commit) run
    cfg = [c for c in cells if c["cell_type"] == "code" and "FULL_COMMIT = False" in src(c)]
    if len(cfg) != 1:
        sys.exit(f"expected one config cell, found {len(cfg)}")
    cfg[0]["source"] = replace_once(src(cfg[0]), "FULL_COMMIT = False", "FULL_COMMIT = True   # ADDED BY US: bench").splitlines(keepends=True)

    # 2. the serve cell becomes the bench; the two helper files are written just before it
    serve = [i for i, c in enumerate(cells) if c["cell_type"] == "code" and "GGAInferenceServer().run()" in src(c)]
    if len(serve) != 1:
        sys.exit(f"expected one serve cell, found {len(serve)}")
    i = serve[0]
    core = (ROOT / "tools/bench/bench_core.py").read_text()
    readers = (ROOT / "tools/local_readers.py").read_text()
    sp = v.get('speed', False)
    bench = (BENCH.replace('__CONFIGS__', v['configs']).replace('__SPEED__', SPEED if sp else '')
             .replace('__SPEED_APPLY__', SPEED_APPLY if sp else '')
             .replace('__AGENT__', 'TimedAgent' if sp else '_diag_make' if v.get('diag') else 'StartStepAgent')
             .replace('__DIAG__', DIAG if v.get('diag') else '').replace('__DIAG_APPLY__', DIAG_APPLY if v.get('diag') else '')
             .replace('__DIAG_END__', '_diag_dump()\n' if v.get('diag') else '')
             .replace('__SPEED_END__', ('_speed_report()\n' + ('_actor_report()\n' if v.get('sized') else '')) if sp else '')
             .replace('__SIZED__', SIZED if v.get('sized') else '')
             .replace('__PRACTICE__', PRACTICE if v.get('practice') else ''))
    cells[i] = code_cell(bench)
    cells[i:i] = [code_cell("import os\nos.makedirs('/kaggle/working/bench', exist_ok=True)\n"),
                  code_cell("%%writefile /kaggle/working/bench/bench_core.py\n" + core),
                  code_cell("%%writefile /kaggle/working/bench/local_readers.py\n" + readers)]
    if v.get('practice'):
        cells[i + 3:i + 3] = [code_cell("%%writefile /kaggle/working/bench/practice_setup.py\n"
                                        + (ROOT / "tools/bench/practice_setup.py").read_text())]

    # 3. title and settings at the top
    assert cells[0]["cell_type"] == "markdown"
    cells[0]["source"] = ["# GGA bench (private test bench, never submitted)\n", "\n",
                          f"Built by tools/patch_bench.py from our {v['from_']} notebook (goodpjw2008's GGA v27, Apache 2.0, "
                          "plus our flag-gated changes). It starts the model in the commit run and plays the sample "
                          "games with the generic agent (no scripted solvers) under each config in BENCH_CONFIGS, "
                          "scored by our local readers. It writes no submission file."]
    cells.insert(1, code_cell(SETTINGS.format(games=v['games'], rounds=v['rounds'], video=v['video'])))
    OUT.write_text(json.dumps(nb, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
