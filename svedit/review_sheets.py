"""Thumbnail sheets for checking picks by eye.

  clips   - start/middle/end frame of every clip in a segments file
  at      - frames at given source times, across videos ("vid:seconds" or "vid:m:ss")
  window  - dense frames (default every 2 s) across one "vid:start:end" span
  vessels - check clip + cut pairs (and lookahead after single-segment vessel musts)
  every   - one frame every N seconds of a finished video (final pass)

    python -m svedit.review_sheets clips segments.txt qa.jpg --videos v1.mp4 v2.mp4
    python -m svedit.review_sheets at check.jpg 1:465 1:20:22 2:170 --videos v1.mp4 v2.mp4
    python -m svedit.review_sheets window zoom.jpg 2:160:270 --step 2 --videos v1.mp4 v2.mp4
    python -m svedit.review_sheets vessels plan.txt vessels_qa.jpg --videos v1.mp4 v2.mp4
    python -m svedit.review_sheets every out.mp4 out10.jpg --step 10
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

from svedit._ffmpeg import find_binary, run_ffmpeg, use_cpu
from svedit.highlight_pick import is_vessel_label, read_plan


def video_duration(video):
    try:
        out = subprocess.run(
            [find_binary("ffprobe"), "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", str(video)],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        return float(out)
    except (subprocess.CalledProcessError, ValueError, RuntimeError):
        return None


def grab(video, t, path, w, h, max_t=None):
    t = max(0.0, t)
    if max_t is not None:
        t = min(t, max(0.0, max_t - 0.2))
    subprocess.run([find_binary("ffmpeg"), "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(video),
                    "-frames:v", "1", "-vf", f"scale={w}:{h}", str(path)], check=True)


def sample3(a0, b0):
    if b0 - a0 <= 2.5:
        return [max(0.0, a0), max(0.0, (a0 + b0) / 2), max(0.0, b0 - 0.1)]
    return [max(0.0, a0 + 1), max(0.0, (a0 + b0) / 2), max(0.0, b0 - 1)]


def mmss(t):
    t = int(t)
    return f"{t // 60}:{t % 60:02d}"


def sheet(tiles, out, cols, w, h, gap_every=0):
    if not tiles:
        raise SystemExit("no frames to render")
    rows = (len(tiles) + cols - 1) // cols
    gap = 8 if gap_every else 0
    S = Image.new("RGB", (cols * w + gap, rows * (h + 14)), "black")
    D = ImageDraw.Draw(S)
    for k, (f, lab) in enumerate(tiles):
        x = k % cols * w + (gap if gap_every and k % cols >= gap_every else 0)
        y = k // cols * (h + 14)
        with Image.open(f) as im:
            S.paste(im, (x, y + 14))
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

    w = sub.add_parser("window")
    w.add_argument("out")
    w.add_argument("span", help="vid:start:end in seconds")
    w.add_argument("--videos", nargs="+", required=True)
    w.add_argument("--step", type=float, default=2)
    w.add_argument("--cols", type=int, default=6)
    w.add_argument("--cpu", action="store_true", help="decode on CPU instead of CUDA")

    vs = sub.add_parser("vessels")
    vs.add_argument("plan", type=Path)
    vs.add_argument("out")
    vs.add_argument("--videos", nargs="+", required=True)
    vs.add_argument("--pad", type=float, default=10, help="seconds step for lookahead after single-segment must")

    e = sub.add_parser("every")
    e.add_argument("video")
    e.add_argument("out")
    e.add_argument("--step", type=float, default=10)
    e.add_argument("--cols", type=int, default=10)
    e.add_argument("--cpu", action="store_true", help="decode on CPU instead of CUDA")
    args = ap.parse_args()

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        if args.cmd == "clips":
            tiles = []
            with open(args.segments, encoding="utf-8-sig") as fh:
                segs = [l.strip().split("|") for l in fh if l.strip()]
            for i, cols in enumerate(segs):
                v, a0, b0 = cols[0], float(cols[1]), float(cols[2])
                for j, t in enumerate(sample3(a0, b0)):
                    f = tmp / f"{i:03d}_{j}.jpg"
                    grab(args.videos[int(v) - 1], t, f, 256, 144)
                    tiles.append((f, f"#{i + 1} v{v} {mmss(t)}"))
            sheet(tiles, args.out, 6, 256, 144, gap_every=3)
            print(args.out, len(segs), "clips")
        elif args.cmd == "at":
            tiles = []
            for i, s in enumerate(args.times):
                v, t = parse_time(s)
                f = tmp / f"{i:03d}.jpg"
                grab(args.videos[v - 1], t, f, 320, 180)
                tiles.append((f, f"v{v} {mmss(t)}"))
            sheet(tiles, args.out, 6, 320, 180)
            print(args.out, len(tiles), "frames")
        elif args.cmd == "window":
            if args.step <= 0:
                raise SystemExit("--step must be > 0")
            vid_s, start_s, end_s = args.span.split(":")
            vid, start, end = int(vid_s), float(start_s), float(end_s)
            if end <= start:
                raise SystemExit(f"invalid span {args.span}: end must be > start")
            tail = [
                "-ss", f"{start:.2f}", "-t", f"{end - start:.2f}",
                "-i", str(args.videos[vid - 1]),
                "-vf", f"fps=1/{args.step},scale=320:180",
                str(tmp / "%04d.jpg"),
            ]
            run_ffmpeg(["-v", "error", "-hwaccel", "cuda", *tail], ["-v", "error", *tail],
                       cpu=use_cpu(args.cpu), check=True)
            fs = sorted(tmp.glob("*.jpg"))
            tiles = []
            for i, f in enumerate(fs):
                t = start + i * args.step
                tiles.append((f, f"v{vid} {mmss(t)} ({int(round(t))}s)"))
            sheet(tiles, args.out, args.cols, 320, 180)
            print(args.out, len(fs), "frames")
        elif args.cmd == "vessels":
            _, musts, _, vessels, _ = read_plan(args.plan)
            items = [("vessel", v, ca, cb, xa, xb, lab) for v, ca, cb, xa, xb, lab in vessels]
            items.extend(("must", v, a, b, lab) for v, a, b, lab, *_ in musts if is_vessel_label(lab))
            if not items:
                raise SystemExit("no vessel or vessel-labelled must entries found in plan")
            items.sort(key=lambda item: (item[1], item[2]))

            dur_cache = {}
            def get_dur(vid):
                if vid not in dur_cache:
                    dur_cache[vid] = video_duration(args.videos[vid - 1])
                return dur_cache[vid]

            tiles = []
            v_idx = m_idx = 0
            for item in items:
                if item[0] == "vessel":
                    _, v, ca, cb, xa, xb, _ = item
                    v_idx += 1
                    max_t = get_dur(v)
                    for j, t in enumerate(sample3(ca, cb)):
                        f = tmp / f"v{v_idx:03d}_clip_{j}.jpg"
                        grab(args.videos[v - 1], t, f, 256, 144, max_t=max_t)
                        tiles.append((f, f"V{v_idx} CLIP v{v} {mmss(t)} ({int(round(t))}s)"))
                    for j, t in enumerate(sample3(xa, xb)):
                        f = tmp / f"v{v_idx:03d}_cut_{j}.jpg"
                        grab(args.videos[v - 1], t, f, 256, 144, max_t=max_t)
                        tiles.append((f, f"V{v_idx} CUT v{v} {mmss(t)} ({int(round(t))}s)"))
                else:
                    _, v, a, b, _ = item
                    m_idx += 1
                    max_t = get_dur(v)
                    for j, t in enumerate(sample3(a, b)):
                        f = tmp / f"m{m_idx:03d}_in_{j}.jpg"
                        grab(args.videos[v - 1], t, f, 256, 144, max_t=max_t)
                        tiles.append((f, f"M{m_idx} IN v{v} {mmss(t)} ({int(round(t))}s)"))
                    for j, mult in enumerate((1, 2, 3)):
                        offset = args.pad * mult
                        t = b + offset
                        if max_t is not None:
                            t = min(t, max(0.0, max_t - 0.2))
                        f = tmp / f"m{m_idx:03d}_after_{j}.jpg"
                        grab(args.videos[v - 1], t, f, 256, 144, max_t=max_t)
                        tiles.append((f, f"M{m_idx} +{int(round(offset))}s v{v} {mmss(t)} ({int(round(t))}s)"))
            sheet(tiles, args.out, 6, 256, 144, gap_every=3)
            print(args.out, v_idx, "vessel", m_idx, "must")
        else:
            tail = ["-i", args.video, "-vf", f"fps=1/{args.step},scale=320:180", str(tmp / "%04d.jpg")]
            run_ffmpeg(["-v", "error", "-hwaccel", "cuda", *tail], ["-v", "error", *tail],
                       cpu=use_cpu(args.cpu), check=True)
            fs = sorted(tmp.glob("*.jpg"))
            sheet([(f, mmss(i * args.step)) for i, f in enumerate(fs)], args.out, args.cols, 320, 180)
            print(args.out, len(fs), "frames")


if __name__ == "__main__":
    main()
