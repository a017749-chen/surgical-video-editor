"""Fast prep for long recordings: keyframe-only GPU decode (with CPU fallback).

These laparoscopy recordings have a keyframe about every second, so decoding
keyframes only (`-skip_frame nokey`) runs at >100x real time instead of ~10x.
One pass writes, per video i:
  f{i}/%05d.jpg  - 320x180 thumbnail every --step s (input for contact_sheets)
  m{i}.raw       - 80x45 grey frame every 1 s (input for highlight_pick motion)

Resumable: a video whose frame folder has a `done` marker is skipped.

    python -m svedit.keyframe_prep work/ v1.mp4 v2.mp4
    python -m svedit.keyframe_prep work/ v1.mp4 v2.mp4 --step 2
    python -m svedit.contact_sheets work/ --step 5 --every 3
"""
import argparse
import time
from pathlib import Path

from svedit._ffmpeg import run_ffmpeg, use_cpu


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("work", type=Path)
    ap.add_argument("videos", nargs="+", type=Path)
    ap.add_argument("--step", type=int, default=5,
                    help="seconds between thumbnails (default 5; use 2 for denser vessel review)")
    ap.add_argument("--cpu", action="store_true", help="decode on CPU instead of CUDA")
    args = ap.parse_args()

    if args.step < 1:
        raise SystemExit("--step must be >= 1")

    cpu = use_cpu(args.cpu)
    for i, video in enumerate(args.videos, 1):
        out = args.work / f"f{i}"
        out.mkdir(parents=True, exist_ok=True)
        if (out / "done").exists():
            continue
        t0 = time.time()
        tail = [
            "-i", str(video), "-an",
            "-filter_complex",
            f"[0:v]fps=1,scale=320:180,split=2[a][b];[a]fps=1/{args.step}[t];[b]scale=80:45,format=gray[m]",
            "-map", "[t]", "-q:v", "4", str(out / "%05d.jpg"),
            "-map", "[m]", "-f", "rawvideo", str(args.work / f"m{i}.raw"),
        ]
        gpu_args = ["-hide_banner", "-loglevel", "error", "-y", "-skip_frame", "nokey", "-hwaccel", "cuda", *tail]
        cpu_args = ["-hide_banner", "-loglevel", "error", "-y", "-skip_frame", "nokey", *tail]
        run_ffmpeg(gpu_args, cpu_args, cpu=cpu, check=True)
        (out / "done").write_text(f"step={args.step}\n", encoding="utf-8")
        print(f"video {i}: done in {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()
