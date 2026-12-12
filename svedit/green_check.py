"""Scan a finished video second by second for green-drape (scope out of body) frames.

    python -m svedit.green_check out.mp4
"""
import subprocess
import sys

import numpy as np


def main():
    video = sys.argv[1]
    raw = subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-hwaccel", "cuda", "-i", video,
        "-vf", "fps=1,scale=160:90", "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ], capture_output=True, check=True).stdout
    d = np.frombuffer(raw, np.uint8).reshape(-1, 90, 160, 3).astype(np.int16)
    r, g, b = d[..., 0], d[..., 1], d[..., 2]
    ratio = ((g > 70) & (g > r * 1.35) & (g > b * 1.25)).mean(axis=(1, 2))
    bad = [f"{i // 60}:{i % 60:02d}" for i, v in enumerate(ratio) if v > 0.2]
    print(f"{len(ratio)} s checked; drape-like seconds: {', '.join(bad) or 'none'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
