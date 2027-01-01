"""Platformer playbook: model-free play for side-view run-and-jump games (platformers, run-and-guns).

make(brief) reads the game's description and controls (the only text a hidden game comes with) for:
  - the move keys (arrows or WASD), the jump key (Space, a letter, or Up), the fire key if there is one,
  - other action keys the controls mention (roll, grenade, ...), tapped now and then.
Then control(s), called every 0.2 s, runs one way holding fire, hops every second or so, and watches whether it is
getting anywhere: the camera scrolling (s.shift) or our character moving (s.me()). When it has not got anywhere for
3 s it tries long jumps, and after 2 s more it turns round, each time also switching between staying on its floor,
climbing (ladders, holding jump) and dropping down. Self-contained on purpose: the notebook
embeds each playbook's source on its own.
"""
import re

MOVE = {"arrows": ("ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"), "wasd": ("a", "d", "w", "s")}


def parse(brief):
    c = brief.get("controls", "") + " "
    cl = c.lower()
    move = "arrows" if "arrow" in cl else "wasd" if "wasd" in cl else "arrows"
    left, right, up, down = MOVE[move]
    jump, fire, used = up, None, set()
    for sent in re.split(r"[.;()]", c):
        s = sent.lower()
        keys = [k.lower() for k in re.findall(r"\b([A-Z])\b", sent)]
        if re.search(r"\bjump", s) and not re.search(r"\b(move|moves|arrow|wasd)\b.*\bjump", s):
            if re.search(r"\bspace(bar)?\b", s):
                jump = "Space"
            elif keys:
                jump = keys[0]
            used.update(keys)
        if fire is None and re.search(r"\b(fire|fires|shoot|shoots|shooting|attack|attacks)\b", s) and "toggle" not in s:
            if re.search(r"\bspace(bar)?\b", s) and jump != "Space":
                fire = "Space"
            elif keys:
                own = [k for k in keys if k not in MOVE["wasd"]] or keys
                fire = own[0]
            used.update(keys)
    extra = []
    for k in re.findall(r"\b([A-Z])\b", c):
        k = k.lower()
        if k not in used and k != fire and k != jump and k not in MOVE["wasd"] and k not in ("r", "p", "m", "f") \
                and k not in extra:                    # R/P/M/F: restart, pause, mute, fullscreen or autofire
            extra.append(k)
    return {"move": move, "jump": jump, "fire": fire, "extra": extra[:3]}


def make(brief):
    cfg = parse(brief)
    left, right, up, down = MOVE[cfg["move"]]
    fire = [cfg["fire"]] if cfg["fire"] else []
    jump = cfg["jump"]

    def control(s):
        m = s.mem
        n = m["n"] = m.get("n", 0) + 1
        if "dir" not in m:
            m.update(dir=1, stuck=0, vert=0)
        # progress over the last 3 s: the camera scrolled sideways, or our character moved sideways, by a real distance
        # (one-step jitter from shots and explosions does not count)
        m["cx"] = m.get("cx", 0) + s.shift[0]
        p = s.me()
        h = m.setdefault("h", [])
        h.append((m["cx"], p.x if p is not None else None))
        del h[:-15]
        xs = [x for _, x in h if x is not None]
        cam = max(c for c, _ in h) - min(c for c, _ in h)
        moved = len(h) < 15 or cam > 40 or (len(xs) >= 5 and max(xs) - min(xs) > 40)
        m["stuck"] = 0 if moved else m["stuck"] + 1
        if m["stuck"] >= 10:                           # 3 s + 2 s without progress: turn round (a sweep back and forth)
            m["dir"] = -m["dir"]
            m["stuck"] = 0
            h.clear()
            m["vert"] = (m["vert"] + 1) % 3           # and explore another level: stay, climb, drop
        run = right if m["dir"] > 0 else left
        keys = [run] + fire
        if m["vert"] == 1 and n % 10 < 5:
            keys.append(up)                            # climb ladders (or keep jumping when Up is the jump)
        elif m["vert"] == 2 and n % 10 < 5:
            keys.append(down)                          # go down ladders, drop through floors
        if cfg["extra"] and n % 25 == 0:               # every 5 s: one action key the controls mention
            k = cfg["extra"][(n // 25) % len(cfg["extra"])]
            return f"tap {k}; hold {'+'.join(keys)}"
        if m["stuck"] >= 3 and n % 4 == 0:             # blocked: long jumps
            return f"hold {'+'.join(keys + [jump])} 450; hold {'+'.join(keys)}"
        if n % 5 == 0:                                 # a hop every second
            return f"hold {'+'.join(keys + [jump])} 200; hold {'+'.join(keys)}"
        return "hold " + "+".join(keys)

    control.cfg = cfg
    return control
