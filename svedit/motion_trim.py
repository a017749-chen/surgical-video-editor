"""Drop the most static seconds of each event window to hit a target length.

Input:  events file, one window per line  `vid|start|end|label`  (seconds)
Output: segments file in the same format, label kept only on each event's first piece.

The cut-off is a percentile applied per window, so quiet but important events
(for example a cystic duct clip) are thinned rather than removed outright.

    python -m svedit.motion_trim events.txt segments.txt --target 600 \
        --videos video1.mp4 video2.mp4
"""
import argparse
import subprocess

import numpy as np

FPS = 4


def motion_per_second(video, start, end):
    raw = subprocess.run([
        "ffmpeg", "-v", "error", "-hwaccel", "cuda", "-ss", str(start), "-t", str(end - start),
        "-i", video, "-vf", f"fps={FPS},scale=160:90,format=gray", "-f", "rawvideo", "-",
    ], capture_output=True, check=True).stdout
    f = np.frombuffer(raw, np.uint8).reshape(-1, 90, 160).astype(np.int16)
    d = np.abs(np.diff(f, axis=0)).mean(axis=(1, 2))
    return np.array([d[i * FPS:(i + 1) * FPS].mean() for i in range(len(d) // FPS)])


def keep_runs(motion, pct, max_gap=2, min_run=5):
    sm = np.convolve(motion, np.ones(3) / 3, mode="same")
    keep = sm >= np.percentile(sm, pct)
    n = len(keep)
    i = 0
    while i < n:  # bridge short static gaps so cuts don't flicker
        if keep[i]:
            i += 1
            continue
        j = i
        while j < n and not keep[j]:
            j += 1
        if 0 < i and j < n and j - i <= max_gap:
            keep[i:j] = True
        i = j
    runs, i = [], 0
    while i < n:
        if not keep[i]:
            i += 1
            continue
        j = i
        while j < n and keep[j]:
            j += 1
        if j - i >= min_run:
            runs.append((i, j))
        i = j
    return runs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("events")
    ap.add_argument("segments")
    ap.add_argument("--videos", nargs="+", required=True)
    ap.add_argument("--target", type=int, default=600, help="seconds")
    args = ap.parse_args()

    events = []
    for line in open(args.events, encoding="utf-8"):
        if line.strip():
            v, a, b, label = line.rstrip("\n").split("|")
            events.append((int(v), int(a), int(b), label))
    motion = [motion_per_second(args.videos[v - 1], a, b) for v, a, b, _ in events]

    def build(pct):
        segs = []
        for (v, a, _, label), m in zip(events, motion):
            for k, (i, j) in enumerate(keep_runs(m, pct)):
                segs.append((v, a + i, a + j, label if k == 0 else ""))
        return segs

    lo, hi = 0.0, 90.0
    for _ in range(40):
        pct = (lo + hi) / 2
        total = sum(b - a for _, a, b, _ in build(pct))
        lo, hi = (pct, hi) if total > args.target else (lo, pct)
    segs = build(pct)

    with open(args.segments, "w", encoding="utf-8") as fh:
        for v, a, b, label in segs:
            fh.write(f"{v}|{a}|{b}|{label}\n")
    kept = sum(1 for *_, label in segs if label)
    print(f"dropped bottom {pct:.1f}% per window; {sum(b - a for _, a, b, _ in segs)} s, "
          f"{len(segs)} pieces, {kept}/{len(events)} events kept")


if __name__ == "__main__":
    main()
