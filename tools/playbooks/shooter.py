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

AIM = os.environ.get("PB_AIM", "nearest")   # test switch: nearest | sweep
MOVE = {"arrows": ("ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"), "wasd": ("a", "d", "w", "s")}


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
    vertical = bool(re.search(r"vertical|fly up|scrolls? (up|down)|from the top|shmup|shoot-'?em-?up", d))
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
    return {"move": move, "fire": fire, "aim": aim, "vertical": vertical, "extra": extra[:5]}


def make(brief):
    cfg = parse(brief)
    left, right, up, down = MOVE[cfg["move"]]
    across = (left, right) if cfg["vertical"] or not cfg["aim"] else (up, down)
    if not cfg["vertical"] and not cfg["aim"]:
        across = (up, down)                            # side-scroller: enemies from the right, drift up and down
    if cfg["vertical"]:
        across = (left, right)

    def control(s):
        m = s.mem
        t = s.t
        n = m["n"] = m.get("n", 0) + 1
        if cfg["extra"] and n % 15 == 0:               # every 3 s: tap one action key the controls mention
            k = cfg["extra"][(n // 15) % len(cfg["extra"])]
            return f"tap {k}"
        d = across[0] if (t % 3.0) < 1.5 else across[1]
        keys = [d]
        if cfg["fire"] != "Mouse":
            keys.append(cfg["fire"])
        if cfg["aim"] or cfg["fire"] == "Mouse":
            tx, ty = m.get("aim", (500, 300))
            if cfg["aim"] and AIM == "sweep":             # spray: the pointer circles the centre, one turn in 2 s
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
