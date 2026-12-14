"""Thumbnail sheets for checking picks by eye.

  clips  - start/middle/end frame of every clip in a segments file
  at     - frames at given source times, across videos ("vid:seconds" or "vid:m:ss")
  every  - one frame every N seconds of a finished video (final pass)

    python -m svedit.review_sheets clips segments.txt qa.jpg --videos v1.mp4 v2.mp4
    python -m svedit.review_sheets at check.jpg 1:465 1:20:22 2:170 --videos v1.mp4 v2.mp4
    python -m svedit.review_sheets every out.mp4 out10.jpg --step 10
"""
import argparse
import glob
import subprocess
import tempfile

from PIL import Image, ImageDraw


def grab(video, t, path, w, h):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(video),
                    "-frames:v", "1", "-vf", f"scale={w}:{h}", path], check=True)


def mmss(t):
    t = int(t)
    return f"{t // 60}:{t % 60:02d}"


def sheet(tiles, out, cols, w, h, gap_every=0):
    rows = (len(tiles) + cols - 1) // cols
    gap = 8 if gap_every else 0
    S = Image.new("RGB", (cols * w + gap, rows * (h + 14)), "black")
    D = ImageDraw.Draw(S)
    for k, (f, lab) in enumerate(tiles):
        x = k % cols * w + (gap if gap_every and k % cols >= gap_every else 0)
        y = k // cols * (h + 14)
        S.paste(Image.open(f), (x, y + 14))
        D.text((x + 2, y + 1), lab, fill="yellow")
    S.save(out, quality=82)


def parse_time(s):
    v, *rest = s.split(":")
    sec = 0.0
    for p in rest:
        sec = sec * 60 + float(p)
    return int(v), sec


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("clips")
    c.add_argument("segments")
    c.add_argument("out")
    c.add_argument("--videos", nargs="+", required=True)
    a = sub.add_parser("at")
    a.add_argument("out")
    a.add_argument("--videos", nargs="+", required=True)
    a.add_argument("times", nargs="+")
    e = sub.add_parser("every")
    e.add_argument("video")
    e.add_argument("out")
    e.add_argument("--step", type=float, default=10)
    e.add_argument("--cols", type=int, default=10)
    args = ap.parse_args()
    tmp = tempfile.mkdtemp()

    if args.cmd == "clips":
        tiles = []
        segs = [l.strip().split("|") for l in open(args.segments, encoding="utf-8") if l.strip()]
        for i, (v, a0, b0, *_) in enumerate(segs):
            a0, b0 = float(a0), float(b0)
            for j, t in enumerate([a0 + 1, (a0 + b0) / 2, b0 - 1]):
                f = f"{tmp}/{i:03d}_{j}.jpg"
                grab(args.videos[int(v) - 1], t, f, 256, 144)
                tiles.append((f, f"#{i + 1} v{v} {mmss(t)}"))
        sheet(tiles, args.out, 6, 256, 144, gap_every=3)
        print(args.out, len(segs), "clips")
    elif args.cmd == "at":
        tiles = []
        for i, s in enumerate(args.times):
            v, t = parse_time(s)
            f = f"{tmp}/{i:03d}.jpg"
            grab(args.videos[v - 1], t, f, 320, 180)
            tiles.append((f, f"v{v} {mmss(t)}"))
        sheet(tiles, args.out, 6, 320, 180)
        print(args.out, len(tiles), "frames")
    else:
        subprocess.run(["ffmpeg", "-v", "error", "-hwaccel", "cuda", "-i", args.video,
                        "-vf", f"fps=1/{args.step},scale=320:180", f"{tmp}/%04d.jpg"], check=True)
        fs = sorted(glob.glob(tmp + "/*.jpg"))
        sheet([(f, mmss(i * args.step)) for i, f in enumerate(fs)], args.out, args.cols, 320, 180)
        print(args.out, len(fs), "frames")


if __name__ == "__main__":
    main()
