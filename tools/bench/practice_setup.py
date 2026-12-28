"""Add the GGA Practice Pack's games to an already-imported harness, for the private bench.

The pack (Kaggle dataset teddybrown414/gga-practice-pack, open-licence games) ships 14 browser games with
score readers in the harness's own Reader/Hook format. Its own install() must run before the first
`import gga`, but our notebook imports the harness early (the agent cells use gga.protocol). So we do the
same job in place instead of building a copied harness:

  * a folder /tmp/gga_practice_assets with assets/ (symlinks to the sample games and the practice games,
    no copies) and games.json (the harness's rows plus the practice rows, published False so the agent
    gets only the brief, like the hidden games);
  * every loaded gga module that imported load_games / ASSETS from gga.spec is pointed at that folder
    (the harness binds them from its own path at import time);
  * the pack's readers are registered in gga.readers.READERS, next to ours.

Nothing under /kaggle/input or data/ is edited. Checked on the Mac by tools/bench/mac_check_practice.py.
"""
from __future__ import annotations

import glob
import json
import os
import shutil
import sys
from pathlib import Path

TWIN = Path("/tmp/gga_practice_assets")
# bounce_back, pulsegrid and a_dark_room score 0 for every agent (forum post 766155), so they are left out.
WORKING = ["g2048", "black_hole_square", "radius_raid", "zero_volt_x", "space_huggers", "elematter",
           "canvas_td", "progress_knight", "klondike", "canvas_cruiser", "puttlab"]


def find_pack(root: str = "/kaggle/input") -> Path:
    hits = []
    for depth in range(1, 6):        # shallow first: a recursive search would walk the model's 185 GB of files
        hits = glob.glob(root + "/*" * depth + "/gga_practice/install.py")
        if hits:
            break
    if not hits:
        raise RuntimeError("the GGA Practice Pack dataset is not attached")
    return Path(hits[0]).parents[1]


def setup(harness: Path, pack: Path, games: list[str] = WORKING, twin: Path = TWIN) -> dict:
    """Make the harness see `games` from the pack; returns {game_id: practice row}."""
    import gga.readers
    import gga.spec

    harness, pack = Path(harness), Path(pack)
    rows = json.loads((pack / "games.json").read_text())["games"]
    missing = sorted(set(games) - set(rows))
    if missing:
        raise KeyError(f"not in the pack: {missing}; it has {sorted(rows)}")
    chosen = {g: rows[g] for g in games}

    if twin.exists():
        shutil.rmtree(twin)
    (twin / "assets").mkdir(parents=True)
    for genre_dir in (harness / "assets").iterdir():               # the sample games, as they are
        if genre_dir.is_dir():
            (twin / "assets" / genre_dir.name).mkdir(exist_ok=True)
            for game_dir in genre_dir.iterdir():
                os.symlink(game_dir, twin / "assets" / genre_dir.name / game_dir.name)
    for g, row in chosen.items():                                   # the practice games
        genre, slug = Path(row["entry"]).parts[:2]
        (twin / "assets" / genre).mkdir(exist_ok=True)
        link = twin / "assets" / genre / slug
        if not link.exists():
            os.symlink(pack / "assets" / genre / slug, link)
    registry = json.loads((harness / "games.json").read_text())
    for g, row in chosen.items():
        registry["games"][g] = {**row, "published": False}         # brief only, like the hidden games
    (twin / "games.json").write_text(json.dumps(registry, indent=2))

    orig_load, orig_assets = gga.spec.load_games, gga.spec.ASSETS
    new_json, new_assets = twin / "games.json", twin / "assets"

    def load_games(path: Path = new_json):
        return orig_load(path)

    patched = []
    for name, mod in list(sys.modules.items()):
        if mod is None or not (name == "gga" or name.startswith("gga.")):
            continue
        if getattr(mod, "load_games", None) is orig_load:
            mod.load_games = load_games
            patched.append(f"{name}.load_games")
        if getattr(mod, "ASSETS", None) == orig_assets:
            mod.ASSETS = new_assets
            patched.append(f"{name}.ASSETS")

    sys.path.insert(0, str(pack))
    from gga_practice.readers import build_readers
    readers = build_readers(chosen)
    gga.readers.READERS.update(readers)

    specs = gga.spec.load_games()
    absent = [g for g in games if g not in specs]
    print(f"practice pack: {len(chosen)} games, {len(readers)} readers, patched {patched}", flush=True)
    if absent or len(readers) != len(chosen):
        raise RuntimeError(f"practice setup incomplete: absent {absent}, readers {sorted(readers)}")
    return chosen
