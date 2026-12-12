"""Cut segments with NVENC, burn a Chinese title on labelled pieces, and join them.

Resumable: finished pieces in <out>.parts/ are skipped, so a run that stops
(power, usage limit, crash) continues where it left off. Delete one piece to redo it.

    python -m svedit.render segments.txt out.mp4 --videos video1.mp4 video2.mp4
"""
import argparse
import subprocess
from pathlib import Path

FONT = "C\\:/Windows/Fonts/msjh.ttc"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("segments", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--videos", nargs="+", required=True)
    ap.add_argument("--title-seconds", type=float, default=4)
    ap.add_argument("--cq", type=int, default=23)
    args = ap.parse_args()

    parts = args.out.with_suffix(".parts")
    parts.mkdir(parents=True, exist_ok=True)
    names = []
    lines = [l.rstrip("\n") for l in open(args.segments, encoding="utf-8") if l.strip()]
    for n, line in enumerate(lines, 1):
        v, a, b, label = line.split("|")
        piece = parts / f"{n:03d}.mp4"
        names.append(piece.name)
        if piece.exists():
            continue
        vf = "null"
        if label:
            (parts / f"{n:03d}.txt").write_text(label, encoding="utf-8")
            vf = (f"drawtext=fontfile='{FONT}':textfile='{n:03d}.txt':fontsize=40:fontcolor=white:"
                  f"box=1:boxcolor=black@0.55:boxborderw=12:x=40:y=40:"
                  f"enable='lt(t,{args.title_seconds})'")
        tmp = piece.with_suffix(".tmp.mp4")
        subprocess.run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-hwaccel", "cuda",
            "-ss", a, "-to", b, "-i", str(Path(args.videos[int(v) - 1]).resolve()), "-vf", vf,
            "-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", str(args.cq), "-b:v", "0",
            "-pix_fmt", "yuv420p", "-r", "30", "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
            tmp.name,
        ], check=True, cwd=parts)
        tmp.replace(piece)
        print(f"piece {n}/{len(lines)} done")

    (parts / "list.txt").write_text("".join(f"file '{p}'\n" for p in names), encoding="utf-8")
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
        "-i", "list.txt", "-c", "copy", "-movflags", "+faststart", str(args.out.resolve()),
    ], check=True, cwd=parts)
    print("done:", args.out)


if __name__ == "__main__":
    main()
