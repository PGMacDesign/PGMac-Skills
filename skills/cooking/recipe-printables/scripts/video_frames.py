#!/usr/bin/env python3
"""Pull photos for a recipe out of a cooking video. Needs ffmpeg on PATH (or
set FFMPEG_PATH).

  sheet  <video> --out DIR [--every 1]
      Contact sheets (6x4 tiles) plus a key listing which timestamp each tile
      is, so you can look at the whole video and pick frames. Also prints a
      caption score per second: 0 means no bright overlay text in the middle
      band of the frame, which is where most short-form videos put captions.

  grid   <video> --at SECONDS --out FILE.png
      One full-size frame with a 40px grid drawn on it, for reading off the
      pixel boxes of caption text before cleaning.

  clean  <video-or-image> [--at SECONDS] --out FILE.jpg
         [--blank X:Y:W:H ...] [--crop W:H:X:Y]
      One frame, with each --blank box painted over from its surroundings
      (ffmpeg delogo: good for a small caption word, smudgy on big areas),
      then cropped. Only blank caption text, never a creator's logo or
      watermark; crop or pick another frame instead.
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


def ffmpeg():
    exe = os.environ.get("FFMPEG_PATH") or shutil.which("ffmpeg")
    if not exe:
        sys.exit("ffmpeg not found. Install it (brew install ffmpeg / apt install ffmpeg) or set FFMPEG_PATH.")
    return exe


def run(args):
    res = subprocess.run([ffmpeg(), "-v", "error", "-y"] + args, capture_output=True)
    if res.returncode != 0:
        sys.exit(res.stderr.decode(errors="replace")[-1500:])
    return res


def probe_size(path):
    res = subprocess.run([ffmpeg(), "-i", str(path)], capture_output=True, text=True)
    import re
    m = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", res.stderr)
    if not m:
        sys.exit(f"couldn't read the video size of {path}")
    return int(m.group(1)), int(m.group(2))


def caption_scores(video, w, h, every):
    """Bright-pixel count in the middle horizontal band, sampled every `every` s."""
    sw = 240
    sh = int(h * sw / w) // 2 * 2
    raw = subprocess.run([ffmpeg(), "-v", "error", "-i", str(video), "-vf", f"fps=1/{every},scale={sw}:{sh}",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    n = len(raw) // (sw * sh)
    y0, y1 = int(sh * 0.40), int(sh * 0.60)
    scores = []
    for i in range(n):
        fr = raw[i * sw * sh:(i + 1) * sw * sh]
        cnt = 0
        for y in range(y0, y1):
            row = fr[y * sw + sw // 8: y * sw + sw * 7 // 8]
            cnt += sum(1 for v in row if v > 245)
        scores.append(cnt)
    return scores


def cmd_sheet(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    w, h = probe_size(a.video)
    tile_w = 300
    run(["-i", a.video, "-vf", f"fps=1/{a.every},scale={tile_w}:-2,tile=6x4", str(out / "sheet%02d.jpg")])
    sheets = sorted(out.glob("sheet*.jpg"))
    scores = caption_scores(a.video, w, h, a.every)
    key = ["Each sheet is 6 tiles across, 4 down, read left to right, top to bottom.",
           f"Tile n (counting from 0 across all sheets) is at n x {a.every} s.", ""]
    for si, s in enumerate(sheets):
        key.append(f"{s.name}: tiles {si * 24}-{si * 24 + 23} = {si * 24 * a.every:.1f}s to {(si * 24 + 23) * a.every:.1f}s")
    key.append("")
    key.append("caption score per sample (0 = no bright text in the middle band):")
    key.append("  ".join(f"{i * a.every:.1f}s:{c}" for i, c in enumerate(scores)))
    (out / "key.txt").write_text("\n".join(key) + "\n")
    print(f"video {w}x{h}; {len(sheets)} sheet(s) in {out}")
    print("\n".join(key))


def cmd_grid(a):
    run(["-ss", str(a.at), "-i", a.video, "-frames:v", "1", "-vf", "drawgrid=w=40:h=40:t=1:c=red@0.6", a.out])
    print(a.out)


def cmd_clean(a):
    filters = []
    for box in a.blank or []:
        x, y, bw, bh = box.split(":")
        filters.append(f"delogo=x={x}:y={y}:w={bw}:h={bh}")
    if a.crop:
        cw, ch, cx, cy = a.crop.split(":")
        filters.append(f"crop={cw}:{ch}:{cx}:{cy}")
    src = ["-ss", str(a.at), "-i", a.input] if a.at is not None else ["-i", a.input]
    vf = ["-vf", ",".join(filters)] if filters else []
    run(src + ["-frames:v", "1", "-q:v", "2"] + vf + [a.out])
    print(a.out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sheet"); s.add_argument("video"); s.add_argument("--out", required=True)
    s.add_argument("--every", type=float, default=1.0, help="seconds between samples (default 1)")
    g = sub.add_parser("grid"); g.add_argument("video"); g.add_argument("--at", type=float, required=True); g.add_argument("--out", required=True)
    c = sub.add_parser("clean"); c.add_argument("input"); c.add_argument("--at", type=float)
    c.add_argument("--out", required=True); c.add_argument("--blank", action="append", help="X:Y:W:H box to paint over (repeatable)")
    c.add_argument("--crop", help="W:H:X:Y")
    a = ap.parse_args()
    {"sheet": cmd_sheet, "grid": cmd_grid, "clean": cmd_clean}[a.cmd](a)


if __name__ == "__main__":
    main()
