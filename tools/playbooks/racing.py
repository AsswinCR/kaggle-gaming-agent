"""Racing playbook: model-free driving for top-down racing games where the camera follows the car.

make(brief) reads the game's description and controls (the only text a hidden game comes with) for the throttle,
brake and steering keys (arrows or WASD). Then control(s), called every 0.2 s:
  - finds which way the car is going from the camera's scroll (s.shift): the car stays in the screen centre and the
    track slides the other way;
  - casts rays from the centre, from 90 degrees left to 90 degrees right of that heading, and measures how far each
    one stays on road (grey asphalt: not colourful, not black, not white);
  - steers toward the ray with the most road ahead, lifts off the throttle before sharp bends, and when it is off the
    road turns toward the nearest road.
Self-contained on purpose: the notebook embeds each playbook's source on its own.
"""
import math
import os
import re

import numpy as np

MOVE = {"arrows": ("ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"), "wasd": ("a", "d", "w", "s")}
DEBUG = os.environ.get("PB_DEBUG") == "1"
ANGLES = [math.radians(a) for a in range(-90, 91, 15)]


def parse(brief):
    cl = (brief.get("controls", "") + " ").lower()
    move = "arrows" if "arrow" in cl or "up/down" in cl or "left/right" in cl else "wasd" if "wasd" in cl else "arrows"
    car = bool(re.search(r"throttle|accelerat|gas\b|brake", cl))
    return {"move": move, "car": car}


def flow(prev, cur):
    """How far the picture slid between two frames, in pixels (sub-pixel phase correlation on the centre crop,
    so the HUD at the edges does not count). Returns (dx, dy, strength)."""
    if prev is None or prev.shape != cur.shape:
        return 0.0, 0.0, 0.0
    h, w = cur.shape[:2]
    y0, y1, x0, x1 = int(h * 0.15), int(h * 0.85), int(w * 0.15), int(w * 0.85)
    a = np.asarray(prev, dtype=np.float32)[y0:y1, x0:x1].mean(-1)
    b = np.asarray(cur, dtype=np.float32)[y0:y1, x0:x1].mean(-1)
    a -= a.mean()
    b -= b.mean()
    win = np.outer(np.hanning(a.shape[0]), np.hanning(a.shape[1])).astype(np.float32)
    fa, fb = np.fft.fft2(a * win), np.fft.fft2(b * win)
    r = fb * np.conj(fa)
    r /= np.abs(r) + 1e-6
    c = np.fft.ifft2(r).real
    iy, ix = np.unravel_index(int(np.argmax(c)), c.shape)
    ph, pw = c.shape

    def sub(cm, c0, cp):                               # parabola through the peak and its neighbours
        d = cm - 2 * c0 + cp
        return 0.0 if abs(d) < 1e-9 else 0.5 * (cm - cp) / d
    dy = iy + sub(c[(iy - 1) % ph, ix], c[iy, ix], c[(iy + 1) % ph, ix])
    dx = ix + sub(c[iy, (ix - 1) % pw], c[iy, ix], c[iy, (ix + 1) % pw])
    if dy > ph / 2:
        dy -= ph
    if dx > pw / 2:
        dx -= pw
    return float(dx), float(dy), float(c[iy, ix])


def road_mask(img):
    """Asphalt: grey (channels close together), neither dark nor bright."""
    img = img.astype(np.int16)
    hi, lo = img.max(-1), img.min(-1)
    mean = img.mean(-1)
    return (hi - lo < 28) & (mean > 70) & (mean < 200)


def ray(mask, cx, cy, a, r0, r1, want=True):
    """Distance along angle a from (cx, cy) until the mask stops being `want` (r1 if it never does)."""
    h, w = mask.shape
    ca, sa = math.cos(a), math.sin(a)
    for r in range(int(r0), int(r1), 3):
        x, y = int(cx + r * ca), int(cy + r * sa)
        if x < 0 or y < 0 or x >= w or y >= h or mask[y, x] != want:
            return r
    return r1


def make(brief):
    cfg = parse(brief)
    left, right, up, down = MOVE[cfg["move"]]

    def control(s):
        m = s.mem
        n = m["n"] = m.get("n", 0) + 1
        img = np.asarray(s._cur)
        h, w = img.shape[:2]
        cx, cy = w / 2.0, h / 2.0
        mask = road_mask(img)
        # heading: the track slides opposite to the car's motion; compare with the frame 0.4 s ago for a clearer signal
        frames = m.setdefault("frames", [])
        frames.append(img)
        del frames[:-3]
        fx, fy, pk = flow(frames[0], img) if len(frames) == 3 else (0.0, 0.0, 0.0)
        vx, vy = (-fx / 2.0, -fy / 2.0) if pk > 0.08 else (0.0, 0.0)
        hx, hy = m.get("hv", (0.0, 0.0))
        if vx or vy:
            hx, hy = 0.5 * hx + 0.5 * vx, 0.5 * hy + 0.5 * vy
        else:
            hx, hy = 0.8 * hx, 0.8 * hy
        m["hv"] = (hx, hy)
        speed = math.hypot(hx, hy)
        r0, r1 = 0.05 * min(h, w), 0.45 * min(h, w)
        under = bool(mask[int(cy), int(cx)] or mask[int(cy), int(cx + r0)] or mask[int(cy), int(cx - r0)]
                     or mask[int(cy + r0), int(cx)] or mask[int(cy - r0), int(cx)])
        if speed < 1.0:                                # not moving yet (or stopped): throttle only
            if DEBUG and n % 2 == 0:
                print(f"PB t={s.t:.1f} flow=({fx:.1f},{fy:.1f},{pk:.2f}) under={under} slow", flush=True)
            return f"hold {up}"
        a = math.atan2(hy, hx)
        on_road = under
        if not on_road:                                # off the road: turn toward the nearest road, anywhere on screen
            best = min(ANGLES, key=lambda d: (ray(mask, cx, cy, a + d, 0, max(h, w), want=False), abs(d)))
        else:
            dist = {d: ray(mask, cx, cy, a + d, r0, r1) for d in ANGLES}
            far = max(dist.values())
            best = min((d for d in ANGLES if dist[d] >= 0.9 * far), key=abs)
        m["best"] = round(math.degrees(best))
        keys = []
        ahead = ray(mask, cx, cy, a, r0, r1) if on_road else 0
        if not on_road:
            keys.append(up) if n % 2 else None         # half throttle on grass: turn tighter
        elif ahead > 0.35 * r1 or abs(best) < math.radians(40) or speed < 3:
            keys.append(up)                            # throttle unless a sharp bend is close
        elif n % 2 == 0:
            keys.append(down)                          # brake a little into sharp bends
        if best > math.radians(8):
            keys.append(right)
        elif best < -math.radians(8):
            keys.append(left)
        out = "hold " + "+".join(keys) if keys else "hold " + up
        if DEBUG and n % 2 == 0:
            print(f"PB t={s.t:.1f} img={w}x{h} flow=({fx:.1f},{fy:.1f},{pk:.2f}) hv=({hx:.1f},{hy:.1f}) "
                  f"head={math.degrees(a):.0f} road={bool(on_road)} ahead={ahead} best={m['best']} -> {out}", flush=True)
        return out

    control.cfg = cfg
    return control
