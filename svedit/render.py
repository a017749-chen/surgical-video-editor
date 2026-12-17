"""Cut segments with NVENC (or CPU libx264 fallback), burn a Chinese title on labelled pieces, and join them.

Resumable: finished pieces in <out>.parts/ are skipped, so a run that stops
(power, usage limit, crash) continues where it left off. Delete one piece to redo it.

Each non-empty line in segments.txt is `vid|start|end[|label[|speed]]`.
The optional 5th `speed` column overrides `--speed` for that clip (leave empty to use `--speed`).

    python -m svedit.render segments.txt out.mp4 --videos video1.mp4 video2.mp4
    python -m svedit.render segments.txt out_1.5x.mp4 --videos video1.mp4 --speed 1.5
"""
import argparse
import math
import subprocess
from pathlib import Path

from svedit._ffmpeg import escape_drawtext_path, find_binary, resolve_font, run_ffmpeg, use_cpu


def atempo_chain(speed: float) -> str:
    """Build an FFmpeg atempo filter chain supporting arbitrary positive speed factors."""
    parts = []
    s = speed
    while s > 2.0:
        parts.append("atempo=2.0")
        s /= 2.0
    while s < 0.5:
        parts.append("atempo=0.5")
        s /= 0.5
    parts.append(f"atempo={s:.6g}")
    return ",".join(parts)


def parse_segment(line: str, default_speed: float = 1.0) -> tuple[str, str, str, str, float]:
    """Parse `vid|start|end[|label[|speed]]`, falling back to `default_speed`."""
    cols = line.split("|", 4)
    if len(cols) < 3:
        raise SystemExit(f"invalid segment line (expected vid|start|end): {line!r}")
    v, a, b = cols[0].strip(), cols[1].strip(), cols[2].strip()
    label = cols[3].strip() if len(cols) > 3 else ""
    speed_s = cols[4].strip() if len(cols) > 4 else ""
    if speed_s:
        try:
            speed = float(speed_s)
        except ValueError as exc:
            raise SystemExit(f"invalid segment speed {speed_s!r} in {line!r}") from exc
        if not math.isfinite(speed) or speed <= 0:
            raise SystemExit(f"segment speed must be finite and > 0, got {speed_s!r} in {line!r}")
    else:
        speed = default_speed
    return v, a, b, label, speed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("segments", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--videos", nargs="+", required=True)
    ap.add_argument("--title-seconds", type=float, default=4)
    ap.add_argument("--cq", type=int, default=23)
    ap.add_argument("--speed", type=float, default=1.0,
                    help="default playback speed multiplier, e.g. 1.5 or 1.8 for reconstruction (default 1.0)")
    ap.add_argument("--cpu", action="store_true", help="encode with libx264 on CPU instead of NVENC")
    args = ap.parse_args()

    if not math.isfinite(args.speed) or args.speed <= 0:
        raise SystemExit("--speed must be finite and > 0")

    cpu = use_cpu(args.cpu)
    font_escaped = escape_drawtext_path(resolve_font())
    parts = args.out.with_suffix(".parts")
    parts.mkdir(parents=True, exist_ok=True)
    names = []
    with open(args.segments, encoding="utf-8-sig") as fh:
        lines = [l.rstrip("\r\n") for l in fh if l.strip() and not l.lstrip().startswith("#")]

    for n, line in enumerate(lines, 1):
        v, a, b, label, speed = parse_segment(line, args.speed)
        piece = parts / f"{n:03d}.mp4"
        names.append(piece.name)
        if piece.exists():
            continue
        if abs(speed - 1.0) < 1e-6:
            filters = ["setpts=PTS-STARTPTS"]
            af = "asetpts=PTS-STARTPTS"
        else:
            filters = [f"setpts=(PTS-STARTPTS)/{speed:.6g}"]
            af = f"{atempo_chain(speed)},asetpts=PTS-STARTPTS"
        if label:
            (parts / f"{n:03d}.txt").write_text(label, encoding="utf-8")
            filters.append(
                f"drawtext=fontfile='{font_escaped}':textfile='{n:03d}.txt':fontsize=40:fontcolor=white:"
                f"box=1:boxcolor=black@0.55:boxborderw=12:x=40:y=40:"
                f"enable='lt(t,{args.title_seconds})'"
            )
        vf = ",".join(filters)
        tmp = piece.with_suffix(".tmp.mp4")
        video_path = str(Path(args.videos[int(v) - 1]).resolve())
        common_audio = [
            "-pix_fmt", "yuv420p", "-r", "30",
            "-af", af, "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
            tmp.name,
        ]
        gpu_args = [
            "-hide_banner", "-loglevel", "error", "-y", "-hwaccel", "cuda",
            "-ss", a, "-to", b, "-i", video_path, "-vf", vf,
            "-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", str(args.cq), "-b:v", "0",
            *common_audio,
        ]
        cpu_args = [
            "-hide_banner", "-loglevel", "error", "-y",
            "-ss", a, "-to", b, "-i", video_path, "-vf", vf,
            "-c:v", "libx264", "-preset", "medium", "-crf", str(args.cq),
            *common_audio,
        ]
        run_ffmpeg(gpu_args, cpu_args, cpu=cpu, check=True, cwd=parts)
        tmp.replace(piece)
        if abs(speed - args.speed) >= 1e-6 or abs(speed - 1.0) >= 1e-6:
            print(f"piece {n}/{len(lines)} done ({speed:g}x)")
        else:
            print(f"piece {n}/{len(lines)} done")

    (parts / "list.txt").write_text("".join(f"file '{p}'\n" for p in names), encoding="utf-8")
    subprocess.run([
        find_binary("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
        "-i", "list.txt", "-c", "copy", "-movflags", "+faststart", str(args.out.resolve()),
    ], check=True, cwd=parts)
    print("done:", args.out)


if __name__ == "__main__":
    main()
