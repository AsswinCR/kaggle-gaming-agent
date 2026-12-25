"""Record Asteroid Capitalist frames with the player ship's true box (from the Phaser game objects).

Every 0.2 s: right after the game draws a frame, copy that frame and read the player sprite's bounds
(world -> screen through the main camera) in the same moment, then do random inputs
(move keys, aim the mouse, sometimes click to shoot).
Output: <out>/fNNN.png and <out>/truth.json (box on the 0-999 grid, x1 y1 x2 y2).
"""
import base64, functools, http.server, io, json, random, sys, threading, time
from PIL import Image
from pathlib import Path
from playwright.sync_api import sync_playwright

SRC = Path(__file__).resolve().parents[2] / 'data/assets/Action/asteroid-capitalist/web_build/dist'
if not SRC.exists():
    SRC = Path(sys.argv[4]) if len(sys.argv) > 4 else SRC
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
steps = int(sys.argv[2]) if len(sys.argv) > 2 else 150
random.seed(int(sys.argv[3]) if len(sys.argv) > 3 else 1)

H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(SRC))
H.log_message = lambda *a: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
JS = (SRC / 'app.js').read_text().replace('var x={score:0};', 'var x={score:0};globalThis.__acState=x;', 1)

FIND = """() => { const g = __acState.app, s = g.scene.getScene('game_world');
  if (!s || !s.sys.isActive()) return null;
  const p = s.children.list.find(c => c.texture && c.texture.key === 'ship' && c.active);
  if (!p) return null; window.__P = p; window.__PF = p.frame.name; return p.frame.name }"""
READ = """() => { const g = __acState.app, s = g.scene.getScene('game_world');
  const W = g.config.width, H = g.config.height;
  let p = window.__P;
  if (!s || !s.sys.isActive()) return {playing: false, W, H};
  if (!p || !p.active || !p.scene) {
    p = s.children.list.find(c => c.texture && c.texture.key === 'ship' && c.frame.name === window.__PF && c.active);
    window.__P = p; }
  if (!p) return {playing: false, W, H};
  const cam = s.cameras.main, b = p.getBounds();
  const sx = v => (v - cam.scrollX) * cam.zoom, sy = v => (v - cam.scrollY) * cam.zoom;
  return {playing: p.visible && p.alpha > 0.3, W, H, x1: sx(b.x), y1: sy(b.y), x2: sx(b.x + b.width), y2: sy(b.y + b.height),
          rot: p.rotation, alpha: p.alpha, tint: p.tintTopLeft, frame: p.frame.name, scroll: [cam.scrollX, cam.scrollY], zoom: cam.zoom} }"""
GRAB = """() => new Promise(res => { const g = __acState.app;
  g.events.once('postrender', () => res({st: window.__READ(), img: g.canvas.toDataURL('image/png')})); })"""
truth = []
with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    pg = b.new_page(viewport={'width': 800, 'height': 600})
    pg.route('**/app.js', lambda r: r.fulfill(body=JS, content_type='application/javascript'))
    pg.goto(f'http://127.0.0.1:{srv.server_port}/index.html')
    pg.wait_for_function('globalThis.__acState && __acState.app'); time.sleep(3)
    canvas = pg.locator('canvas').first
    bb = canvas.bounding_box()
    for _ in range(10):
        pg.mouse.click(bb['x'] + bb['width'] / 2, bb['y'] + bb['height'] * 720 / 1080); time.sleep(1); pg.keyboard.press('Space'); time.sleep(1.5)
        f = pg.evaluate(FIND)
        if f: break
    print('player frame', f)
    pg.evaluate('window.__READ = ' + READ)
    keys = ['w', 'a', 's', 'd', 'ArrowUp', 'ArrowLeft', 'ArrowDown', 'ArrowRight', None]
    for i in range(steps):
        r = pg.evaluate(GRAB)          # picture and position from the same drawn frame
        s = r['st']
        im = Image.open(io.BytesIO(base64.b64decode(r['img'].split(',', 1)[1]))).convert('RGB')
        im.resize((800, 450), Image.BOX).save(out / f'f{i:03d}.png')
        if s.get('x1') is not None:
            kx, ky = 1000.0 / s['W'], 1000.0 / s['H']
            s['box'] = [round(s['x1'] * kx), round(s['y1'] * ky), round(s['x2'] * kx), round(s['y2'] * ky)]
            s['playing'] = s['playing'] and 0 <= s['box'][0] and s['box'][2] <= 999 and 0 <= s['box'][1] and s['box'][3] <= 999
        else:
            s['box'] = [0, 0, 1, 1]; s['playing'] = False
        truth.append(s)
        pg.mouse.move(bb['x'] + random.uniform(0.1, 0.9) * bb['width'], bb['y'] + random.uniform(0.1, 0.9) * bb['height'])
        if random.random() < 0.3:
            pg.mouse.down(); pg.mouse.up()
        key = random.choice(keys)
        if key: pg.keyboard.down(key)
        time.sleep(0.2)
        if key: pg.keyboard.up(key)
    b.close()
(out / 'truth.json').write_text(json.dumps(truth))
pl = [t for t in truth if t['playing']]
print('frames', len(truth), 'playing', len(pl), 'first', truth[0].get('box'), 'rot range',
      round(min(t['rot'] for t in pl), 2) if pl else None, round(max(t['rot'] for t in pl), 2) if pl else None,
      'scroll changes', len({tuple(map(round, t['scroll'])) for t in pl}), 'box centres', [((t['box'][0]+t['box'][2])//2, (t['box'][1]+t['box'][3])//2) for t in truth[::15]])
