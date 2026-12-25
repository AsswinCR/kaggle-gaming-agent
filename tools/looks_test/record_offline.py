"""Record Off Line frames together with the game's own player position (ground truth).

Every 0.2 s (the controllers' 5 Hz): pause the game, take a picture of the canvas, read
player.x/y/width/height from the game's JS, resume, then hold a random arrow key.
Output: <out>/fNNN.png and <out>/truth.json  (boxes on the 0-999 grid, x1 y1 x2 y2).
"""
import functools, http.server, json, random, sys, threading, time
from pathlib import Path
from playwright.sync_api import sync_playwright

SRC = Path(__file__).resolve().parents[2] / 'data/assets/Racing/off-line/web_build/src'
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
steps = int(sys.argv[2]) if len(sys.argv) > 2 else 150
random.seed(int(sys.argv[3]) if len(sys.argv) > 3 else 1)

H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(SRC))
H.log_message = lambda *a: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()

READ = """() => ({x: player.x, y: player.y, w: player.width, h: player.height,
                 W: g.canvas.width, H: g.canvas.height, playing: gameScene.visible,
                 hurt: player.inner.y})"""
truth = []
with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    pg = b.new_page(viewport={'width': 700, 'height': 700})
    pg.goto(f'http://127.0.0.1:{srv.server_port}/index.html')
    pg.wait_for_function('typeof gameScene !== "undefined" && gameScene')
    canvas = pg.locator('canvas').first
    pg.keyboard.press('Space'); time.sleep(0.5)
    keys = ['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', None]
    for i in range(steps):
        pg.evaluate('g.pause()')
        png = canvas.screenshot()
        s = pg.evaluate(READ)
        pg.evaluate('g.resume()')
        (out / f'f{i:03d}.png').write_bytes(png)
        k = 1000.0 / s['W']
        s['box'] = [round(s['x'] * k), round(s['y'] * k), round((s['x'] + s['w']) * k), round((s['y'] + s['h']) * k)]
        truth.append(s)
        if not s['playing']:
            pg.keyboard.press('Space')
        key = random.choice(keys)
        if key: pg.keyboard.down(key)
        time.sleep(0.2)
        if key: pg.keyboard.up(key)
    b.close()
(out / 'truth.json').write_text(json.dumps(truth))
print('frames', len(truth), 'playing', sum(t['playing'] for t in truth), 'first box', truth[0]['box'],
      'canvas', truth[0]['W'], 'x', truth[0]['H'])
