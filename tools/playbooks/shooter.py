"""Shooter playbook: model-free play for shoot-'em-ups, arena shooters and run-and-guns.

make(brief) reads the game's description and controls (the only text a hidden game comes with) for:
  - the fire key (Z, Space, left mouse button, ...), the move keys (arrows or WASD),
  - whether the mouse aims, and which way enemies come from (vertical shoot-'em-up: from the top),
  - other action keys the controls mention (bombs, boosts, energy), tapped now and then.
Then control(s), called every 0.2 s, keeps firing all the time, aims the pointer at the moving thing nearest the
screen centre (mouse-aim games), and drifts along the axis that crosses the enemies' path, changing direction every
couple of seconds and never staying at an edge. Simple on purpose: in our tests holding fire beat a clever
dodge-and-aim autopilot (journal 61) and fixed patterns beat clever programs (journal 66).
"""
import math
import os
import re

import numpy as np

AIM = os.environ.get("PB_AIM", "colour")   # test switch: me | nearest | sweep | colour
DODGE = os.environ.get("PB_DODGE", "nearest")   # test switch: nearest (back off from the closest) | repel (from all)
MOVE = {"arrows": ("ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"), "wasd": ("a", "d", "w", "s")}


def targets(s, cell=8, min_px=3):
    """Coloured things on screen (enemies are usually coloured; the player, shots and stars usually white or grey),
    leaving out pixels that have not changed for 5 s (HUD). [(x, y, pixels)] on the 0-999 grid, biggest first."""
    img = np.asarray(s._cur, dtype=np.int16)
    hi, lo = img.max(-1), img.min(-1)
    mask = (hi - lo > 80) & (hi > 90)
    st = getattr(s, "_static", None)
    if st is not None and st.shape == mask.shape:
        mask &= ~st
    H, W = mask.shape
    gh, gw = H // cell, W // cell
    if gh == 0 or gw == 0:
        return []
    g = mask[:gh * cell, :gw * cell].reshape(gh, cell, gw, cell).sum((1, 3))
    on = g >= min_px
    seen = np.zeros_like(on)
    out = []
    for i, j in zip(*np.nonzero(on)):
        if seen[i, j]:
            continue
        stack, cells = [(i, j)], []
        seen[i, j] = True
        while stack:
            a, b = stack.pop()
            cells.append((a, b))
            for da, db in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                c, d = a + da, b + db
                if 0 <= c < gh and 0 <= d < gw and on[c, d] and not seen[c, d]:
                    seen[c, d] = True
                    stack.append((c, d))
        w = sum(int(g[a, b]) for a, b in cells)
        y = sum((a + 0.5) * int(g[a, b]) for a, b in cells) / w * cell
        x = sum((b + 0.5) * int(g[a, b]) for a, b in cells) / w * cell
        out.append((x * 1000.0 / W, y * 1000.0 / H, w))
    out.sort(key=lambda o: -o[2])
    return out[:20]


def parse(brief):
    d = (brief.get("description", "") + " ").lower()
    c = brief.get("controls", "") + " "
    cl = c.lower()
    move = "arrows" if "arrow" in cl else "wasd" if "wasd" in cl else "arrows"
    fire, fire_keys = None, set()
    for sent in re.split(r"[.;()]", c):
        s = sent.lower()
        if not re.search(r"\b(fire|fires|shoot|shoots|shooting|attack)\b", s) or "toggle" in s:
            continue
        keys = [k.lower() for k in re.findall(r"\b([A-Z])\b", sent)]
        fire_keys.update(keys)
        if re.search(r"\bspace(bar)?\b", s):
            fire = "Space"
        elif keys:                                     # a key before the mouse: it leaves the pointer free
            own = [k for k in keys if k not in MOVE["wasd"]] or keys
            fire = own[0]
        elif re.search(r"left (mouse )?(button|click)|mouse button|left-click|\bclick", s):
            fire = "Mouse"
        if fire:
            break
    fire = fire or "Space"
    aim = bool(re.search(r"mouse (to )?aim|aim with the mouse|mouse aims|move the mouse to aim", cl))
    vertical = bool(re.search(r"vertical|fly up|scrolls? (up|down)|from the top|from above|shmup|shoot-'?em-?up"
                              r"|descend|invader|falling|bullet.?hell", d))
    side = bool(re.search(r"side.?scroll|horizontal|from the right|fly right", d))
    extra = []
    for k in re.findall(r"\b([A-Z])\b", c):
        k = k.lower()
        if k not in fire_keys and k != fire and k not in MOVE["wasd"] + ("f",) and k not in extra:   # F: autofire toggle
            extra.append(k)
    if move == "arrows":                               # with arrow movement, W/A/S/D can be actions too
        for k in re.findall(r"\b([WASD])\b", c):
            k = k.lower()
            if k not in fire_keys and k != fire and k not in extra:
                extra.append(k)
    return {"move": move, "fire": fire, "aim": aim, "vertical": vertical, "side": side, "extra": extra[:5]}


def make(brief):
    cfg = parse(brief)
    left, right, up, down = MOVE[cfg["move"]]
    if cfg["vertical"]:                                # enemies from the top: drift left and right
        across = ((left,), (right,))
    elif cfg["aim"] or cfg["side"]:                    # mouse-aim arena, or enemies from the right: up and down
        across = ((up,), (down,))
    else:                                              # direction unknown: drift on both axes, so one of them counts
        across = ((left, up), (right, down))

    def control(s):
        m = s.mem
        t = s.t
        n = m["n"] = m.get("n", 0) + 1
        if cfg["extra"] and n % 15 == 0:               # every 3 s: tap one action key the controls mention
            k = cfg["extra"][(n // 15) % len(cfg["extra"])]
            return f"tap {k}"
        keys = list(across[0] if (t % 3.0) < 1.5 else across[1])
        if cfg["fire"] != "Mouse":
            keys.append(cfg["fire"])
        if cfg["aim"] or cfg["fire"] == "Mouse":
            tx, ty = m.get("aim", (500, 300))
            if cfg["aim"] and AIM == "colour":           # aim at the coloured thing nearest our ship; back away
                p = s.me()
                cx, cy = (p.x, p.y) if p is not None else (500, 500)
                tg = [o for o in targets(s) if (o[0] - cx) ** 2 + (o[1] - cy) ** 2 > 400]
                if tg:
                    x, y, _ = min(tg, key=lambda o: (o[0] - cx) ** 2 + (o[1] - cy) ** 2)
                    tx, ty = int(x), int(y)
                    m["aim"] = (tx, ty)
                    if DODGE == "repel":               # move away from every coloured thing near us, closest most
                        px = py = 0.0
                        for ox, oy, _ in tg:
                            dx, dy = ox - cx, oy - cy
                            d2 = dx * dx + dy * dy
                            if d2 < 350 ** 2:
                                px -= dx / d2
                                py -= dy / d2
                        mag = math.hypot(px, py)
                        if mag > 1.0 / 300:
                            keys = []
                            if abs(px) > 0.4 * mag:
                                keys.append(right if px > 0 else left)
                            if abs(py) > 0.4 * mag:
                                keys.append(down if py > 0 else up)
                    elif (x - cx) ** 2 + (y - cy) ** 2 < 250 ** 2:
                        keys = [(left if x > cx else right) if abs(x - cx) > abs(y - cy) else (up if y > cy else down)]
            elif cfg["aim"] and AIM == "sweep":             # spray: the pointer circles the centre, one turn in 2 s
                a = t * math.pi
                tx, ty = int(500 + 300 * math.cos(a)), int(500 + 300 * math.sin(a))
            elif cfg["aim"]:
                mv = [b for b in s.moving() if b.n >= 3 and not b.static]
                cx, cy = 500, 500
                if AIM == "me":                              # aim from our ship when its motion is known
                    p = s.me()
                    if p is not None:
                        cx, cy = p.x, p.y
                        m["me_hits"] = m.get("me_hits", 0) + 1
                        mv = [b for b in mv if (b.x - cx) ** 2 + (b.y - cy) ** 2 > 900]
                if mv:
                    b = min(mv, key=lambda b: (b.x - cx) ** 2 + (b.y - cy) ** 2)
                    tx, ty = int(b.x), int(b.y)
                    m["aim"] = (tx, ty)
            return f"hold {'+'.join(keys)}+Mouse {tx} {ty}"
        return "hold " + "+".join(keys)

    control.cfg = cfg
    return control
