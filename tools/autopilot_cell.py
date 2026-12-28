# ---- ADDED BY US (kaggle_gaming_agent, ours4): shooter autopilot, see docs/research/shooter_autopilot.md ----------
# Not a stand-alone module: tools/patch_looks_ours4.py pastes this text into the agent cell, after the Controller
# class, where Blob, Controller, OURS_STATS, _np, _math, re and os are defined.
#
# The coach writes one line, SHOOTER: move=arrows fire=z aim=up, instead of a controller. Then this fixed controller
# plays every grid point (0.2 s) with no model: find the player, dodge what moves toward it, keep firing, aim.
OURS_AUTOPILOT = os.environ.get('GGA_AUTOPILOT', '0') == '1'   # parked (journal 61): off unless asked for
AP_DEBUG = os.environ.get('GGA_AP_DEBUG') == '1'
AP_ORACLE = None                     # tests only: a function giving the player's true Blob (or None)
print('ours4: shooter autopilot', OURS_AUTOPILOT)
AP_HORIZON = (0.1, 0.25, 0.4, 0.6)   # seconds ahead the dodge looks
AP_SAFE = 70                         # grid units of clearance wanted around a threat (plus both objects' sizes)
AP_SPEED0 = 350                      # assumed player speed (grid units per second) until it is measured
AP_EDGE = 50                         # keep this far from the edges of the game area
AP_HOME_W = 0.4                      # pull back toward home (cost per 1000 grid units)
AP_ATTACK_W = 0.8                    # pull into line with the target (aim=up/down/left/right/facing)
AP_STICK = 0.03                      # bonus for keeping the last direction (less jitter)
AP_ME_HITS = 3                       # probe: moves along the keys needed before an object counts as the player
AP_PROBE_S = 0.4                     # player not found yet: each probe direction is held this long
AP_LOST_CALLS = 25                   # no player found for this many calls (5 s): hand back to the coach / actor
AP_FIRE_GAP = 3                      # the fire key is let go every 3rd call, so games that fire per press fire again
AP_NAMES_ENEMY = ('enemy', 'enemies', 'target', 'foe', 'alien', 'asteroid', 'ship')
_AP_LINE = re.compile(r'(?im)^[ \t*#]*SHOOTER[ \t*]*:[ \t]*(.*)$')
_AP_MOVE = {'arrows': ('ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'), 'wasd': ('a', 'd', 'w', 's')}
_AP_FIRE = {'space': 'Space', 'enter': 'Enter', 'shift': 'Shift', 'mouse': 'Mouse', 'click': 'Mouse', 'auto': '',
            'none': ''}
_AP_AIM = ('mouse', 'up', 'down', 'left', 'right', 'facing', 'none')
_AP_DIRS = _np.array([(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)], dtype=float)
_AP_DIRS[5:] *= 0.7071
OURS_STATS.update(ap_start=0, ap_calls=0, ap_player=0, ap_probe=0, ap_threat=0, ctl_code=0)
AUTOPILOT_DOC = ("\nShooters and dodging games (enemies or bullets coming at the player, the player fires): instead of CODE you "
                 "can switch on the built-in autopilot with one line, SHOOTER: move=arrows|wasd|mouse fire=space|z|x|"
                 "mouse|auto aim=mouse|up|down|left|right|facing|none (aim = where shots go: mouse = toward the pointer, "
                 "up = a vertical shoot-'em-up, facing = the way the player last moved). It finds the player, dodges "
                 "anything moving toward it, keeps firing and lines up with or points at the nearest enemy, five times "
                 "a second. Name the player (and an enemy) in OBJECTS so it can follow them. Repeat the SHOOTER line in "
                 "every reply while it should play; it hands back on menus and game-over screens, where you play; "
                 "SHOOTER: none stops it. Not for platformers that need jumps, puzzles or menus.\n")


def ap_config(text):
    """The SHOOTER line of a coach reply: None (no line), 'off', or the settings dict."""
    m = _AP_LINE.search(text or '')
    if not m:
        return None
    body = m.group(1).strip().lower()
    if not body or body.startswith(('none', 'no', 'off', 'stop', '-', 'n/a')):
        return 'off'
    kv = dict(re.findall(r'(move|fire|aim|player)\s*[=:]\s*([a-z0-9_]+)', body))
    move = {'arrow': 'arrows', 'keys': 'arrows', 'cursor': 'arrows', 'wsad': 'wasd', 'pointer': 'mouse'}.get(
        kv.get('move', 'arrows'), kv.get('move', 'arrows'))
    if move not in ('arrows', 'wasd', 'mouse', 'none'):
        move = 'arrows'
    fire = kv.get('fire', 'space')
    fire = _AP_FIRE.get(fire, fire if len(fire) == 1 else 'Space')
    aim = kv.get('aim', 'none')
    aim = aim if aim in _AP_AIM else 'none'
    return {'move': move, 'fire': fire, 'aim': aim, 'player': kv.get('player', 'player')}


def ap_line(cfg):
    return f"SHOOTER: move={cfg['move']} fire={cfg['fire'] or 'auto'} aim={cfg['aim']} player={cfg['player']}"


class Autopilot:
    """A controller function (fn(s) -> command line) for shooters; its memory lives here, so a renewed autopilot
    with the same settings keeps what it learned (home, the player's speed)."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.m = {}

    def _see(self, s, name):
        try:
            return s.see(name)
        except KeyError:
            return None

    def _player(self, s):
        m, tr = self.m, s._tracker
        p, src = s.me(), 'me'
        if AP_ORACLE is not None:
            p, src = AP_ORACLE(), 'oracle'
        if p is None:
            p, src = self._see(s, self.cfg['player']), 'see'
        if p is None:
            p, src = self._probe_me(s), 'probe'
        if p is None and tr is not None and tr.follow:
            p, src = _make_point(500, 500, 40, 40), 'centre'      # the camera follows the player
        if p is None and m.get('p') and s.t - m['p_t'] < 1.0:
            p, src = _make_point(*m['p']), 'last'
        if p is not None and src in ('me', 'see', 'probe', 'oracle'):
            if m.get('p') and any(m.get('u', (0, 0))) and 0.1 < s.t - m['p_t'] < 0.5:
                v = _math.hypot(p.x - m['p'][0], p.y - m['p'][1]) / (s.t - m['p_t'])
                if 40 < v < 2000:
                    m['v'] = 0.8 * m.get('v', AP_SPEED0) + 0.2 * v
            m['p'], m['p_t'] = (p.x, p.y, p.w, p.h), s.t
            if 'home' not in m:
                m['home'] = (min(800, max(200, p.x)), min(850, max(150, p.y)))
        return p, src

    def _probe_me(self, s):
        """Looser than s.me(): the tracked object whose last moves went the way the keys we held pointed, at
        least AP_ME_HITS times and more than any other object."""
        tr, m = s._tracker, self.m
        if tr is None:
            return None
        votes = m.setdefault('votes', {})
        seen_h = m.setdefault('seen_h', {})
        live = {}
        for t in tr.tracks:
            if t.get('seen') != tr.t or t.get('blob') is None or t['blob'].static:
                continue
            live[id(t)] = t
            h = t.get('hist')
            if not h or h[-1] is seen_h.get(id(t)):
                continue                                         # no new move measured for it
            seen_h[id(t)] = h[-1]
            u0, u1, rx, ry, p0, p1, shared = h[-1]
            if shared or (not any((u0, u1)) and not any((p0, p1))):
                continue
            mv = _math.hypot(rx, ry)
            if mv < 3:
                votes[id(t)] = votes.get(id(t), 0) - 0.3
                continue
            cos = max(((rx * a + ry * b) / (mv * _math.hypot(a, b)) for a, b in ((u0, u1), (p0, p1)) if a or b),
                      default=0)
            votes[id(t)] = votes.get(id(t), 0) + (1 if cos > 0.7 else -1)
        for k in [k for k in votes if k not in live]:
            del votes[k]
            seen_h.pop(k, None)
        if not votes:
            return None
        best = max(votes, key=votes.get)
        rest = max([v for k, v in votes.items() if k != best] or [0])
        if votes[best] >= AP_ME_HITS and votes[best] >= rest + 2:
            OURS_STATS['ap_probe_me'] = OURS_STATS.get('ap_probe_me', 0) + 1
            return live[best]['blob']
        return None

    def _threats(self, s, p):
        """(N, 6) array of x, y, vx, vy, radius, size of the things that move, the player left out."""
        tr = s._tracker
        if tr is None:
            return _np.zeros((0, 6))
        gx, gy, pk = tr.shift
        known = pk >= CTL_SHIFT_MIN
        rows = []
        for t in tr.tracks:
            if t.get('seen') != tr.t:
                continue
            b = t.get('blob')
            if b is None or b.static or b.w > 250 or b.h > 250:
                continue
            if p is not None and abs(b.x - p.x) <= max(8, p.w / 2) and abs(b.y - p.y) <= max(8, p.h / 2):
                continue                                         # the player itself
            vx, vy = t.get('velocity') or (0.0, 0.0)
            if known and _math.hypot(vx - gx / 0.2, vy - gy / 0.2) < 25 and _math.hypot(gx, gy) > 2:
                continue                                         # scrolls with the scenery: background
            moving = _math.hypot(vx, vy) > 20 or t.get('sample_velocity') is not None
            if p is not None and moving and (b.x - p.x) * vx + (b.y - p.y) * vy > 0:
                continue                                         # moving away from us (our own shots too)
            if not moving and len(t.get('hist', ())) < 2:
                continue                                         # still and new: decoration until it moves
            rows.append((b.x, b.y, vx, vy, (b.w + b.h) / 4, b.n))
        return _np.array(rows, dtype=float).reshape(-1, 6)

    def _target(self, s, p, th):
        for name in AP_NAMES_ENEMY:
            try:
                foes = s.all(name)
            except KeyError:
                continue
            if foes and p is not None:
                f = s.nearest(foes, p.x, p.y)
                return s.lead(f, 0.25)
            if foes:
                return s.lead(foes[0], 0.25)
        if len(th) == 0:
            return None
        big = th[th[:, 5] >= 0.5 * th[:, 5].max()]                # bullets are small: aim at the larger things
        if p is None:
            i = int(_np.argmax(big[:, 5]))
        else:
            i = int(_np.argmin(_np.hypot(big[:, 0] - p.x, big[:, 1] - p.y)))
        x, y, vx, vy = big[i, :4]
        return (int(min(999, max(0, x + 0.25 * vx))), int(min(999, max(0, y + 0.25 * vy))))

    def _dodge(self, p, th, target):
        m, cfg = self.m, self.cfg
        v = m.get('v', AP_SPEED0)
        hz = _np.array(AP_HORIZON)
        dirs = _AP_DIRS
        # my position for each direction and look-ahead: (9, H, 2)
        mine = _np.array([p.x, p.y])[None, None, :] + dirs[:, None, :] * (v * _np.minimum(hz, 0.45))[None, :, None]
        cost = _np.zeros(len(dirs))
        if len(th):
            fut = th[None, :, :2] + th[None, :, 2:4] * hz[:, None, None]          # (H, N, 2)
            d = _np.linalg.norm(mine[:, :, None, :] - fut[None, :, :, :], axis=-1)  # (9, H, N)
            safe = AP_SAFE + th[:, 4][None, None, :] + (p.w + p.h) / 4
            w = (1.0 / hz)[None, :, None]                                          # sooner = worse
            cost += (_np.clip(1 - d / safe, 0, None) ** 2 * w).sum(axis=(1, 2))
        lo, hi = AP_EDGE, 999 - AP_EDGE
        out = _np.clip(lo - mine, 0, None) + _np.clip(mine - hi, 0, None)
        cost += (out.sum(-1) / 50.0).sum(-1)
        end = mine[:, -1, :]
        hx, hy = m.get('home', (500, 600))
        cost += AP_HOME_W * _np.hypot(end[:, 0] - hx, end[:, 1] - hy) / 1000.0
        if target is not None and cfg['aim'] in ('up', 'down', 'facing'):
            cost += AP_ATTACK_W * _np.abs(end[:, 0] - target[0]) / 1000.0           # under / over it
        if target is not None and cfg['aim'] in ('left', 'right', 'facing'):
            cost += AP_ATTACK_W * _np.abs(end[:, 1] - target[1]) / 1000.0           # in its row
        last = m.get('u', (0, 0))
        cost -= AP_STICK * ((dirs[:, 0] == last[0]) & (dirs[:, 1] == last[1]))
        k = int(_np.argmin(cost))
        return (float(_np.sign(dirs[k, 0])), float(_np.sign(dirs[k, 1]))), float(cost[k]), float(cost[0])

    def _command(self, s, u, p, target):
        cfg, m = self.cfg, self.m
        keys = []
        if cfg['move'] in _AP_MOVE:
            L, R, U, D = _AP_MOVE[cfg['move']]
            keys += [L] if u[0] < 0 else [R] if u[0] > 0 else []
            keys += [U] if u[1] < 0 else [D] if u[1] > 0 else []
            if cfg['aim'] == 'facing' and not u[0] and target is not None and p is not None:
                keys.append(L if target[0] < p.x else R)                       # turn toward it
        fire = cfg['fire']
        firing = fire and (s.n % AP_FIRE_GAP != AP_FIRE_GAP - 1)
        if cfg['move'] == 'mouse':
            if p is not None:
                px, py = int(min(999, max(0, p.x + u[0] * 120))), int(min(999, max(0, p.y + u[1] * 120)))
            else:
                px, py = 500, 600
            if firing and fire != 'Mouse':
                keys.append(fire)
            if firing and fire == 'Mouse':
                return f"hold {'+'.join(keys + ['Mouse'])} {px} {py}"
            return f'move {px} {py}' + (f"; hold {'+'.join(keys)}" if keys else '')
        if firing and fire != 'Mouse':
            keys.append(fire)
        ax, ay = target if (target is not None and cfg['aim'] == 'mouse') else (
            (p.x, max(0, p.y - 200)) if p is not None else (500, 400))
        if fire == 'Mouse':
            if firing:
                return f"hold {'+'.join(keys + ['Mouse'])} {int(ax)} {int(ay)}"
            return f'move {int(ax)} {int(ay)}' + (f"; hold {'+'.join(keys)}" if keys else '')
        if cfg['aim'] == 'mouse':
            return f'move {int(ax)} {int(ay)}' + (f"; hold {'+'.join(keys)}" if keys else '')
        return f"hold {'+'.join(keys)}" if keys else 'wait 100'

    def __call__(self, s):
        m = self.m
        OURS_STATS['ap_calls'] += 1
        p, src = self._player(s)
        th = self._threats(s, p)
        target = self._target(s, p, th)
        m['lost'] = m.get('lost', 0) + 1 if p is None else 0
        if m['lost'] > AP_LOST_CALLS:
            m['lost'] = 0
            OURS_STATS['ap_lost'] = OURS_STATS.get('ap_lost', 0) + 1
            return 'DONE'                                        # no player: a menu, a cut scene or not a shooter
        if p is None:
            OURS_STATS['ap_probe'] += 1
            u = [(1.0, 0.0), (-1.0, 0.0), (0.0, -1.0), (0.0, 1.0)][int(s.t / AP_PROBE_S) % 4]
        else:
            OURS_STATS['ap_player'] += 1
            u, c_best, c_stay = self._dodge(p, th, target)
            OURS_STATS['ap_threat'] += c_stay > 0.05
        m['u'] = u
        m['src'] = src
        if AP_DEBUG and s.n % 5 == 0:
            tr = s._tracker
            live = [t for t in tr.tracks if t.get('seen') == tr.t] if tr is not None else []
            vel = sum(1 for t in live if t.get('sample_velocity') is not None)
            top = sorted(m.get('votes', {}).values(), reverse=True)[:3]
            print(f"[ap] t={s.t:5.1f} src={src} p={p!r} u={u} tracks={len(live)} vel={vel} votes={top} "
                  f"shift={tuple(round(v, 1) for v in tr.shift) if tr else None} follow={getattr(tr, 'follow', None)} "
                  f"threats={len(th)} tracker_t={getattr(tr, 't', None)}", flush=True)
        return self._command(s, u, p, target)
