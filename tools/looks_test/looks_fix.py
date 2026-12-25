"""Prototype fixes on top of looks_only (the v27 looks code), for the offline test only.

1. Colour can change (damage flash, tint): when the colour search loses an object that was seen
   in the last 1.5 s, look for its SHAPE in a wide window around where it was.
2. When that shape search finds it, learn its new colours as an extra look (up to 4 per object),
   so the next flash is found by colour straight away.
3. A rough coach box that half-misses the object is refused as 'empty'; try once more 1.5x bigger.
"""
from looks_only import *          # noqa: F401,F403  (same module contents)
import looks_only as _L
import numpy as _np

ALT_MAX = 4
SHAPE_KEEP = 0.55
SHAPE_REACH = 2.0                  # search window radius, in object sizes


class Looks(_L.Looks):
    def __init__(self):
        super().__init__()
        self.alts = {}             # name -> [Look, ...]  (first = the one the coach named)

    def learn(self, name, snap, box):
        r = super().learn(name, snap, box)
        if r == 'empty':
            x, y, w, h = box
            r = super().learn(name, snap, (x, y, min(450, w * 1.5), min(450, h * 1.5)))
        if r in ('new', 'moved'):
            self.alts[name] = [self.items[name]]
        return r

    def _shape(self, name, p):
        """Best template match of any look of this object in a wide window around p (pixels)."""
        view = self.view
        H, W = view.shape[:2]
        best = (0.0, None)
        for k in self.alts.get(name, [self.items[name]]):
            R = int(SHAPE_REACH * max(k.w, k.h))
            x0, y0 = max(0, p[0] - R), max(0, p[1] - R)
            x1, y1 = min(W, p[0] + R), min(H, p[1] + R)
            roi = view[y0:y1, x0:x1]
            if roi.shape[0] <= k.h or roi.shape[1] <= k.w:
                continue
            for tp in k.tpl:
                r = _L._cv2.matchTemplate(roi, tp, _L._cv2.TM_CCOEFF_NORMED)
                _, v, _, (px, py) = _L._cv2.minMaxLoc(r)
                if 1.01 >= v > best[0]:
                    best = (float(v), (x0 + px + k.w // 2, y0 + py + k.h // 2, k))
        return best

    def _see(self, name):
        alts = self.alts.get(name) or [self.items[name]]
        first = self.items[name]
        c = []
        for k in alts:                                  # each known look, the coach's first
            self.items[name] = k
            c = super()._see(name)
            if c:
                break
        self.items[name] = first
        if c:
            return c
        p = self.pos.get(name)
        if p is None or self.t - p[2] > 1.5 or _L._cv2 is None:
            return c
        v, hit = self._shape(name, p)
        if v < SHAPE_KEEP:
            return c
        x, y, k = hit
        H, W = self.view.shape[:2]
        self.pos[name] = (x, y, self.t)
        self.moved[name] = self.t
        if len(alts) < ALT_MAX:                         # remember this colouring as another look
            try:
                nk = _L.Look(self.view, x * 1000.0 / W, y * 1000.0 / H, k.w * 1000.0 / W, k.h * 1000.0 / H)
                if nk.stands_out >= _L.LOOK_OUT:
                    nk.scen, nk.seen, nk.fixed = None, _L._collections.deque(maxlen=50), True
                    nk.fixed = first.fixed
                    nk.scen = None
                    self.alts.setdefault(name, [first]).append(nk)
            except Exception:
                pass
        return [(x, y, v)]
