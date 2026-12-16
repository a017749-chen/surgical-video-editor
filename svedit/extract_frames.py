"""Extract one thumbnail every N seconds from each source video (GPU decode with CPU fallback).

Resumable: a video whose frame folder already has a `done` marker is skipped.

    python -m svedit.extract_frames work/ video1.mp4 video2.mp4 --step 5
"""
import argparse
from pathlib import Path

from svedit._ffmpeg import run_ffmpeg, use_cpu


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("work", type=Path)
    ap.add_argument("videos", nargs="+", type=Path)
    ap.add_argument("--step", type=int, default=5, help="seconds between thumbnails")
    ap.add_argument("--cpu", action="store_true", help="decode on CPU instead of CUDA")
    args = ap.parse_args()

    cpu = use_cpu(args.cpu)
    for i, video in enumerate(args.videos, 1):
        out = args.work / f"f{i}"
        out.mkdir(parents=True, exist_ok=True)
        if (out / "done").exists():
            continue
        tail = [
            "-i", str(video), "-an",
            "-vf", f"fps=1/{args.step},scale=320:180", "-q:v", "4",
            str(out / "%05d.jpg"),
        ]
        gpu_args = ["-hide_banner", "-loglevel", "error", "-y", "-hwaccel", "cuda", *tail]
        cpu_args = ["-hide_banner", "-loglevel", "error", "-y", *tail]
        run_ffmpeg(gpu_args, cpu_args, cpu=cpu, check=True)
        (out / "done").touch()
        print(f"video {i}: frames extracted")


if __name__ == "__main__":
    main()
