"""Draw the README's animated diagrams (docs/media/*.svg). Plain SVG and CSS: GitHub plays them as images.

    .venv/bin/python tools/make_diagrams.py

People who ask their system for reduced motion see a still picture.
"""
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "docs" / "media"
BG, PANEL, INK, DIM, GREEN, AMBER, BLUE = "#0d1117", "#1b2330", "#e6edf3", "#9aa7b4", "#3fb950", "#e3a53a", "#58a6ff"
STILL = "@media (prefers-reduced-motion: reduce){*{animation:none!important}}"


def svg(name, w, h, label, css, body):
    (OUT / name).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{label}">'
        f'<style>text{{font-family:ui-sans-serif,-apple-system,"Segoe UI",Helvetica,Arial,sans-serif;fill:{INK}}}'
        f'.dim{{fill:{DIM}}}{css}{STILL}</style><rect width="{w}" height="{h}" rx="14" fill="{BG}"/>{body}</svg>\n')


def hero():
    known = {3, 12, 18, 29}
    tiles = []
    for i in range(32):
        x, y = 452 + (i % 8) * 46, 40 + (i // 8) * 46
        if i in known:
            tiles.append(f'<g><rect x="{x}" y="{y}" width="38" height="38" rx="8" fill="{GREEN}"/>'
                         f'<path d="M{x+14} {y+11}l12 8-12 8z" fill="{BG}"/></g>')
        else:
            tiles.append(f'<g class="q" style="animation-delay:{(i * 7 % 32) * .12:.2f}s"><rect x="{x}" y="{y}" width="38" height="38" rx="8" fill="{PANEL}"/>'
                         f'<text x="{x+19}" y="{y+26}" text-anchor="middle" font-size="19" class="dim">?</text></g>')
    svg("hero.svg", 850, 250, "32 games: 4 to practise on and 28 hidden", "@keyframes q{0%,70%,100%{opacity:1}85%{opacity:.35}}.q{animation:q 3.9s infinite}",
        '<text x="36" y="84" font-size="31" font-weight="700">Can an AI play a game</text>'
        '<text x="36" y="124" font-size="31" font-weight="700">it has never seen?</text>'
        f'<rect x="36" y="152" width="14" height="14" rx="3" fill="{GREEN}"/><text x="60" y="164" font-size="15">4 games we can practise on</text>'
        f'<rect x="36" y="178" width="14" height="14" rx="3" fill="{PANEL}"/><text x="60" y="190" font-size="15">28 hidden until the final test</text>' + "".join(tiles))


def clock():
    n, cycle = 25, 6.0                      # 25 frames = 1.25 s of game time, shown over 5 s of a 6 s loop
    body = ['<text x="36" y="46" font-size="20" font-weight="700">The game never waits</text>',
            '<text x="36" y="70" font-size="14" class="dim">One decision by our first vision agent takes 1.25 s. Shown in slow motion.</text>',
            '<text x="36" y="118" font-size="15">Game</text><text x="36" y="172" font-size="15">Agent</text>']
    for i in range(n):
        body.append(f'<rect class="f" style="animation-delay:{i * .2 - cycle:.1f}s" x="{100 + i * 28}" y="100" width="22" height="26" rx="4" fill="{BLUE}"/>')
    body += [f'<rect x="100" y="154" width="694" height="26" rx="6" fill="{PANEL}"/>',
             f'<rect class="think" x="100" y="154" width="694" height="26" rx="6" fill="{AMBER}"/>',
             f'<text x="112" y="172" font-size="14" font-weight="600" style="fill:{BG}">looks, thinks, then presses one key</text>',
             '<text x="100" y="212" font-size="14" class="dim">25 frames go by before that single action is sent.</text>']
    svg("clock.svg", 850, 236, "While the agent makes one decision, the game runs 25 frames",
        f"@keyframes f{{0%,1%{{opacity:.15}}3%,96%{{opacity:1}}100%{{opacity:.15}}}}.f{{animation:f {cycle}s linear infinite both}}"
        f"@keyframes t{{0%{{transform:scaleX(.36)}}83%,100%{{transform:scaleX(1)}}}}.think{{transform-origin:100px 0;animation:t {cycle}s linear infinite}}", "".join(body))


def scores():
    # mean normalized score x 100, comparison cmp1 (3 seeds, one minute each), journal entry 3
    rows = [("Asteroid Capitalist", 0.0, 7.1), ("Off Line", 0.7, 2.5), ("Blarglike", 0.1, 0.1)]
    full, x0, y = 520, 190, 104
    body = ['<text x="36" y="46" font-size="20" font-weight="700">How far from human?</text>',
            '<text x="36" y="70" font-size="14" class="dim">Percent of the human baseline. Average of 3 one-minute runs.</text>']
    for name, a1, a2 in rows:
        body.append(f'<text x="36" y="{y+22}" font-size="15">{name}</text>')
        for k, (v, c, who) in enumerate(((a1, DIM, "Agent 1"), (a2, GREEN, "Agent 2"))):
            yy = y + k * 20
            body.append(f'<rect x="{x0}" y="{yy}" width="{full}" height="14" rx="4" fill="{PANEL}"/>'
                        f'<rect class="b" x="{x0}" y="{yy}" width="{max(2, v / 100 * full):.1f}" height="14" rx="2" fill="{c}"/>'
                        f'<text x="{x0+full+12}" y="{yy+12}" font-size="13">{who}: {v:.1f}%</text>')
        y += 60
    body.append(f'<text x="{x0+full}" y="94" font-size="13" text-anchor="end" class="dim">human = full bar</text>')
    svg("scores.svg", 850, 288, "Agent 2 reaches 7.1, 2.5 and 0.1 percent of human level; agent 1 reaches 0, 0.7 and 0.1",
        f"@keyframes b{{0%{{transform:scaleX(0)}}25%,100%{{transform:scaleX(1)}}}}.b{{transform-origin:{x0}px 0;animation:b 6s ease-out infinite}}", "".join(body))


def history():
    # public leaderboard scores of our submissions, in order (mean where there were 2 runs); journal entries 16-69
    rows = [("Gemma 4 vision agent (ours)", .102, DIM), ("Gemma + start step", .108, DIM),
            ("Gemma + several moves per reply", .086, DIM), ("Qwen stack, no sample scripts", .148, BLUE),
            ("Gemma + sample-game scripts", .323, DIM), ("Qwen + sample scripts (public v22)", .351, BLUE),
            ("+ score tracker (2 runs)", .352, GREEN), ("Looks base (public v27, 2 runs)", .373, BLUE),
            ("ours1: re-plan on scene change", .371, GREEN), ("ours2: sturdier object tracker (2 runs)", .3765, GREEN),
            ("ours5: run unlabelled coach code", .378, GREEN), ("ours6: + 30 s program hold", .351, AMBER)]
    x0, full, top, step, vmax = 330, 420, 92, 24, .45
    X = lambda v: x0 + v / vmax * full
    body = ['<text x="36" y="44" font-size="20" font-weight="700">Public leaderboard, submission by submission</text>',
            '<text x="36" y="68" font-size="14" class="dim">Grey: own Gemma agents. Blue: public baselines we measured. '
            'Green: our changes. Amber: a change that hurt.</text>']
    for t in (0, .1, .2, .3, .4):
        body.append(f'<line x1="{X(t):.1f}" y1="{top-8}" x2="{X(t):.1f}" y2="{top + len(rows)*step}" stroke="{PANEL}"/>'
                    f'<text x="{X(t):.1f}" y="{top + len(rows)*step + 18}" font-size="12" class="dim" text-anchor="middle">{t:.1f}</text>')
    for i, (name, v, c) in enumerate(rows):
        y = top + i * step
        body.append(f'<text x="{x0-12}" y="{y+13}" font-size="13" text-anchor="end">{name}</text>'
                    f'<rect x="{x0}" y="{y+2}" width="{v / vmax * full:.1f}" height="14" rx="3" fill="{c}"/>'
                    f'<text x="{X(v)+8:.1f}" y="{y+14}" font-size="12">{v:.3f}</text>')
    body.append(f'<line x1="{X(.4):.1f}" y1="{top-8}" x2="{X(.4):.1f}" y2="{top + len(rows)*step}" stroke="{AMBER}" stroke-dasharray="4 4"/>'
                f'<text x="{X(.4):.1f}" y="{top + len(rows)*step + 36}" font-size="12" text-anchor="middle" style="fill:{AMBER}">next target</text>')
    svg("history.svg", 850, top + len(rows) * step + 52,
        "Public scores of our submissions, from 0.102 for the first Gemma agent to 0.378 for ours5; ours6 fell to 0.351",
        "", "".join(body))


def architecture():
    def box(x, y, w, h, title, sub, c):
        return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{PANEL}" stroke="{c}" stroke-width="2"/>'
                f'<text x="{x + w/2}" y="{y + h/2 - 4}" font-size="15" font-weight="700" text-anchor="middle">{title}</text>'
                f'<text x="{x + w/2}" y="{y + h/2 + 16}" font-size="12" class="dim" text-anchor="middle">{sub}</text>')

    def arrow(x1, y1, x2, y2, both=False):
        b = ' marker-start="url(#h)"' if both else ''
        return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{DIM}" stroke-width="1.6" marker-end="url(#h)"{b}/>'

    def label(x, y, t, anchor="middle"):
        return f'<text x="{x}" y="{y}" font-size="12" class="dim" text-anchor="{anchor}">{t}</text>'

    body = [f'<defs><marker id="h" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
            f'<path d="M0 0L10 5L0 10z" fill="{DIM}"/></marker></defs>',
            '<text x="36" y="40" font-size="20" font-weight="700">How the current agent plays</text>',
            box(36, 130, 150, 80, "Browser game", "20 fps, pixels only", INK),
            box(300, 70, 250, 70, "Actor", "Qwen3.8-Flash-Next, ~0.25 s per move", BLUE),
            box(300, 200, 250, 70, "Controller", "coach-written Python, every 0.2 s", GREEN),
            box(640, 135, 180, 70, "Coach", "same model, every 6-15 s", AMBER),
            arrow(190, 150, 296, 108, both=True), arrow(190, 192, 296, 234, both=True),
            label(243, 167, "frames in,"), label(243, 183, "actions out"),
            arrow(638, 158, 554, 110), label(606, 120, "plan", "start"),
            arrow(638, 184, 554, 232), label(576, 262, "code + objects to track", "start"),
            f'<path d="M111 130 V60 H730 V133" fill="none" stroke="{DIM}" stroke-width="1.6" stroke-dasharray="5 4" marker-end="url(#h)"/>'
            '<text x="420" y="54" font-size="12" class="dim" text-anchor="middle">screenshot + history</text>']
    svg("architecture.svg", 850, 300,
        "The game sends frames to a fast actor model and a coach-written controller, which send back keys and mouse "
        "actions; a slower coach reads screenshots and writes the plan, the objects to track and the controller code",
        "", "".join(body))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    hero(), clock(), scores(), history(), architecture()
    print("drew", ", ".join(p.name for p in sorted(OUT.glob("*.svg"))))
