"""Turn recorded runs into a labelled side-by-side GIF for the README. Needs ffmpeg.

    .venv/bin/python tools/make_gif.py out.gif --start 15 --seconds 24 --speed 2 \\
        --crop 1600:900:0:0 --panel 400x225 "013:Agent 1 - random keys" "031:Agent 2 - reads the brief"

Each panel is <run number>:<label>. --start is game time, so every panel shows the same moment
(approximately: the recording can drift a little from the game's clock).
"""
import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
BAR, GAP, BG, INK = 30, 8, (13, 17, 23), (230, 237, 243)


def frames(run: str, args, folder: Path) -> list[Path]:
    run_dir = next((ROOT / "runs").glob(f"{run}_*"))
    video = next((run_dir / "video").glob("*.webm"))
    offset = -json.loads((run_dir / "result.json").read_text())["video_start_s"]     # video time of game time 0
    w, h = args.panel.split("x")
    folder.mkdir()
    subprocess.run(["ffmpeg", "-v", "error", "-ss", str(offset + args.start), "-t", str(args.seconds), "-i", str(video),
                    "-vf", f"setpts=PTS/{args.speed},fps={args.fps},crop={args.crop},scale={w}:{h}:flags=lanczos",
                    str(folder / "%04d.png")], check=True)
    return sorted(folder.glob("*.png"))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("panels", nargs="+")
    ap.add_argument("--start", type=float, default=0)
    ap.add_argument("--seconds", type=float, default=20)
    ap.add_argument("--speed", type=float, default=2)
    ap.add_argument("--fps", type=int, default=10)
    ap.add_argument("--crop", required=True, help="w:h:x:y in game pixels")
    ap.add_argument("--panel", default="400x225")
    args = ap.parse_args()
    w, h = map(int, args.panel.split("x"))
    font = ImageFont.load_default(size=15)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        columns, labels = [], []
        for i, panel in enumerate(args.panels):
            run, label = panel.split(":", 1)
            columns.append(frames(run, args, tmp / f"in{i}"))
            labels.append(label)
        (tmp / "out").mkdir()
        for n, row in enumerate(zip(*columns)):
            sheet = Image.new("RGB", (w * len(row) + GAP * (len(row) - 1), h + BAR), BG)
            draw = ImageDraw.Draw(sheet)
            for i, (path, label) in enumerate(zip(row, labels)):
                x = i * (w + GAP)
                sheet.paste(Image.open(path), (x, BAR))
                draw.text((x + w / 2, BAR / 2), label, fill=INK, font=font, anchor="mm")
            sheet.save(tmp / "out" / f"{n:04d}.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(args.fps), "-i", str(tmp / "out" / "%04d.png"),
                        "-filter_complex", "split[a][b];[a]palettegen=max_colors=96:stats_mode=diff[p];"
                        "[b][p]paletteuse=dither=none:diff_mode=rectangle", args.out], check=True)
    print(args.out, f"{Path(args.out).stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
