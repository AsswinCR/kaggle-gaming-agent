"""ours2 = ours1 + a sturdier looks tracker (found by the Mac test, docs/JOURNAL.md entries 43-44).

    .venv/bin/python tools/patch_looks_ours2.py     kaggle/looks_v27_notebook.ipynb -> kaggle/looks_ours2_notebook.ipynb

Applies everything in tools/patch_looks_ours1.py, then:

3. OURS_LOOKFIX (GGA_LOOKFIX, default on). The looks tracker scores colour first and drops anything below the bar
   before checking the shape, so an object that changes colour (damage flash, tint) is lost even when its shape
   still matches. And a rough coach box that half-misses the object is refused as 'empty'.
   - lost an object seen in the last 1.5 s -> search for its SHAPE in a window 2 sizes around where it was;
   - found that way -> learn its new colours as an extra look (up to 4 per object), so the next flash is found at once;
   - a coach box refused as 'empty' -> try once more 1.5x bigger.
   Mac test (true positions read from the games' code), share of frames on target:
     Off Line      14-46% -> 72-96%
     Asteroid      49-71% -> unchanged (its problem is a look-alike, not a lost object)
   Only s.see()/the single-object path changes; s.all() (every=True) is as before.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patch_looks_ours1 as ours1  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "kaggle/looks_v27_notebook.ipynb"
OUT = ROOT / "kaggle/looks_ours2_notebook.ipynb"
replace_once = ours1.replace_once

FLAG = """OURS_LOOKFIX = os.environ.get('GGA_LOOKFIX', '1') == '1'  # ADDED BY US (ours2): sturdier looks tracker
print('ours2: looks fix', OURS_LOOKFIX)
"""

LOOKS_FIX = '''# ---- ADDED BY US (kaggle_gaming_agent, ours2): sturdier looks, see tools/patch_looks_ours2.py ----------------------
LOOK_ALT_MAX = 4                   # looks kept per object (the coach's box + colourings found by shape)
LOOK_SHAPE_KEEP = 0.55             # shape match needed to accept a lost object found again by shape
LOOK_SHAPE_REACH = 2.0             # shape search window radius, in object sizes
LOOK_SHAPE_AGE = 1.5               # only for objects seen this many seconds ago or less


class LooksFix(Looks):
    """Looks that survive a change of colour and a rough coach box."""

    def __init__(self):
        super().__init__()
        self.alts = {}             # name -> [Look, ...]; the first is the one the coach named

    def learn(self, name, snap, box):
        r = super().learn(name, snap, box)
        if r == 'empty':           # a rough box that half-misses the object: its colours spill into the ring
            x, y, w, h = box
            r = super().learn(name, snap, (x, y, min(450, w * 1.5), min(450, h * 1.5)))
        if r in ('new', 'moved'):
            self.alts[name] = [self.items[name]]
        return r

    def _shape(self, name, p):
        """Best pattern match of any look of this object in a wide window around p (pixels)."""
        view = self.view
        H, W = view.shape[:2]
        best = (0.0, None)
        for k in self.alts.get(name) or [self.items[name]]:
            R = int(LOOK_SHAPE_REACH * max(k.w, k.h))
            x0, y0 = max(0, p[0] - R), max(0, p[1] - R)
            roi = view[y0:min(H, p[1] + R), x0:min(W, p[0] + R)]
            if roi.shape[0] <= k.h or roi.shape[1] <= k.w:
                continue
            for tp in k.tpl:
                if tp.shape[:2] != (k.h, k.w):
                    continue
                r = _cv2.matchTemplate(roi, tp, _cv2.TM_CCOEFF_NORMED)
                _, v, _, (px, py) = _cv2.minMaxLoc(r)
                if 1.01 >= v > best[0]:
                    best = (float(v), (x0 + px + k.w // 2, y0 + py + k.h // 2, k))
        return best

    def _see(self, name):
        first = self.items[name]
        alts = self.alts.get(name) or [first]
        c = []
        try:
            for k in alts:                              # each known look, the coach's first
                self.items[name] = k
                c = super()._see(name)
                if c:
                    break
        finally:
            self.items[name] = first
        if c:
            return c
        p = self.pos.get(name)
        if p is None or self.t - p[2] > LOOK_SHAPE_AGE or _cv2 is None:
            return c
        v, hit = self._shape(name, p)
        if v < LOOK_SHAPE_KEEP:
            return c
        x, y, k = hit
        H, W = self.view.shape[:2]
        self.pos[name] = (x, y, self.t)
        self.moved[name] = self.t
        if len(alts) < LOOK_ALT_MAX:                    # remember this colouring as another look
            try:
                nk = Look(self.view, x * 1000.0 / W, y * 1000.0 / H, k.w * 1000.0 / W, k.h * 1000.0 / H)
                if nk.stands_out >= LOOK_OUT:
                    nk.fixed, nk.scen, nk.seen = first.fixed, None, _collections.deque(maxlen=50)
                    self.alts.setdefault(name, [first]).append(nk)
            except Exception:
                pass
        return [(x, y, v)]


if OURS_LOOKFIX:
    Looks = LooksFix


'''


def patch_agent(code: str) -> str:
    code = ours1.patch_agent(code)
    code = replace_once(code, "print('ours1: replan', OURS_REPLAN, '| objects-name fix', OURS_OBJ_FIX)\n",
                        "print('ours1: replan', OURS_REPLAN, '| objects-name fix', OURS_OBJ_FIX)\n" + FLAG)
    code = replace_once(code, "\n\nclass CtlState:\n", "\n\n" + LOOKS_FIX + "class CtlState:\n")
    return code


def main() -> None:
    nb = json.loads(SRC.read_text())
    cells = [c for c in nb["cells"] if c["cell_type"] == "code" and "class QwenAgent" in "".join(c["source"])]
    if len(cells) != 1:
        sys.exit(f"expected one agent cell, found {len(cells)}")
    cells[0]["source"] = patch_agent("".join(cells[0]["source"])).splitlines(keepends=True)
    nb["cells"].insert(0, {"cell_type": "markdown", "metadata": {}, "source": [
        "# Looks + our fixes v2 (private copy)\n", "\n",
        "goodpjw2008's GGA notebook version 27 (B2 + B19 looks, Apache 2.0), plus changes by us: the coach is asked "
        "again soon after a scene change (GGA_REPLAN), OBJECTS names may end in digits (GGA_OBJFIX), and the looks "
        "tracker finds an object again by shape when its colour changes and retries a rough box (GGA_LOOKFIX). "
        "Set any of them to 0 for the original behaviour."]})
    OUT.write_text(json.dumps(nb, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
