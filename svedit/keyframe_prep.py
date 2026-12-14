"""Fast prep for long recordings: keyframe-only GPU decode.

These laparoscopy recordings have a keyframe about every second, so decoding
keyframes only (`-skip_frame nokey`) runs at >100x real time instead of ~10x.
One pass writes, per video i:
  f{i}/%05d.jpg  - 320x180 thumbnail every 5 s (input for contact_sheets)
  m{i}.raw       - 80x45 grey frame every 1 s (input for highlight_pick motion)

Resumable: a video whose frame folder has a `done` marker is skipped.

    python -m svedit.keyframe_prep work/ v1.mp4 v2.mp4
    python -m svedit.contact_sheets work/ --step 5 --every 3
"""
import argparse
import subprocess
import time
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("work", type=Path)
    ap.add_argument("videos", nargs="+", type=Path)
    args = ap.parse_args()

    for i, video in enumerate(args.videos, 1):
        out = args.work / f"f{i}"
        out.mkdir(parents=True, exist_ok=True)
        if (out / "done").exists():
            continue
        t0 = time.time()
        subprocess.run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-skip_frame", "nokey", "-hwaccel", "cuda", "-i", str(video), "-an",
            "-filter_complex",
            "[0:v]fps=1,scale=320:180,split=2[a][b];[a]fps=1/5[t];[b]scale=80:45,format=gray[m]",
            "-map", "[t]", "-q:v", "4", str(out / "%05d.jpg"),
            "-map", "[m]", "-f", "rawvideo", str(args.work / f"m{i}.raw"),
        ], check=True)
        (out / "done").touch()
        print(f"video {i}: done in {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()
