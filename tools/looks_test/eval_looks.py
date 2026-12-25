"""Score the looks tracker against the game's true player box.
Usage (from tools/looks_test, with looks_only.py = the v27 looks code extracted there, not in git): eval_looks.py <recording dir> [module name]   (module default: looks_only)
Scenarios: exact coach box once; noisy coach box once; noisy coach box every 15 s (like the real coach).
"""
import importlib, json, random, sys
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).parent))
L = importlib.import_module(sys.argv[2] if len(sys.argv) > 2 else 'looks_only')

rec = Path(sys.argv[1]); T = json.load(open(rec / 'truth.json'))
views = [L.look_view(Image.open(rec / f'f{i:03d}.png')) for i in range(len(T))]
STEP = 0.2


def noisy(box, rnd):
    x1, y1, x2, y2 = box; w, h = x2 - x1, y2 - y1
    cx, cy = (x1 + x2) / 2 + rnd.uniform(-20, 20), (y1 + y2) / 2 + rnd.uniform(-20, 20)
    k = rnd.uniform(0.8, 1.4); w, h = w * k, h * k
    return [round(cx - w / 2), round(cy - h / 2), round(cx + w / 2), round(cy + h / 2)]


def run(every, rnd):
    lk = L.Looks(); found = good = wrong = n = 0; errs = []; said = []; due = True
    for i, (v, t) in enumerate(zip(views, T)):
        lk.update(v, i * STEP)
        due = due or bool(every and i % every == 0)
        if due and t['playing']:                    # the coach boxes the player only when it can be seen
            due = False
            b = t['box'] if rnd is None else noisy(t['box'], rnd)
            b = [min(999, max(0, c)) for c in b]
            said.append(lk.learn('player', lk.snapshot(), L.look_names('player %d %d %d %d' % tuple(b))['player']))
        if not t['playing']:
            continue
        n += 1
        g = lk.get('player') if 'player' in lk.items else []
        if not g:
            continue
        found += 1
        cx, cy = (t['box'][0] + t['box'][2]) / 2, (t['box'][1] + t['box'][3]) / 2
        e = ((g[0][0] - cx) ** 2 + (g[0][1] - cy) ** 2) ** 0.5; errs.append(e)
        size = max(t['box'][2] - t['box'][0], t['box'][3] - t['box'][1])
        good += e < size / 2; wrong += e > size
    return dict(n=n, found=found / n, right=good / n, wrong=wrong / n, med_err=float(np.median(errs)) if errs else None, said=said)


def show(name, rs):
    f = lambda k: np.mean([r[k] for r in rs])
    print(f"{name:28s} found {f('found'):5.0%}  on-target {f('right'):5.0%}  wrong-thing {f('wrong'):5.0%}"
          f"  median-miss {np.median([r['med_err'] for r in rs if r['med_err'] is not None]):5.1f}   coach-box results {rs[0]['said'][:4]}")


print('recording', rec.name, '| frames', len(T), '| playing', sum(t['playing'] for t in T), '| player size', T[0]['box'][2] - T[0]['box'][0], 'of 1000; on target = within half its size')
show('exact box, once', [run(0, None)])
show('rough box, once (x5)', [run(0, random.Random(s)) for s in range(5)])
show('rough box, every 15s (x5)', [run(75, random.Random(s)) for s in range(5)])
