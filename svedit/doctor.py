"""Environment and GPU smoke-test diagnostics for surgical-video-editor.

    python -m svedit.doctor
"""
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

from svedit._ffmpeg import escape_drawtext_path, find_binary, resolve_font


def _version_line(binary: str) -> str:
    out = subprocess.run([binary, "-version"], capture_output=True, text=True, check=True).stdout
    return out.splitlines()[0].strip() if out else ""


def main() -> int:
    ok = True

    print(f"[OK] Python {platform.python_version()} ({sys.executable})")

    try:
        import numpy as np
        print(f"[OK] numpy {np.__version__}")
    except Exception as exc:
        print(f"[FAIL] numpy: {exc}")
        ok = False

    try:
        import PIL
        print(f"[OK] Pillow {PIL.__version__}")
    except Exception as exc:
        print(f"[FAIL] Pillow: {exc}")
        ok = False

    ffmpeg = ffprobe = None
    try:
        ffmpeg = find_binary("ffmpeg")
        print(f"[OK] ffmpeg: {ffmpeg} | {_version_line(ffmpeg)}")
    except Exception as exc:
        print(f"[FAIL] ffmpeg: {exc}")
        ok = False

    try:
        ffprobe = find_binary("ffprobe")
        print(f"[OK] ffprobe: {ffprobe} | {_version_line(ffprobe)}")
    except Exception as exc:
        print(f"[FAIL] ffprobe: {exc}")
        ok = False

    font = resolve_font()
    if font.is_file():
        print(f"[OK] font: {font}")
    else:
        print(f"[FAIL] font not found: {font} (set SVEDIT_FONT to override)")
        ok = False

    if ffmpeg and ffprobe and font.is_file():
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                tmp = Path(tmpdir)
                title_file = tmp / "title.txt"
                title_file.write_text("測試中文標題", encoding="utf-8")
                clip = tmp / "smoke.mp4"
                vf = (
                    f"drawtext=fontfile='{escape_drawtext_path(font)}':textfile='title.txt':"
                    f"fontsize=24:fontcolor=white:box=1:boxcolor=black@0.5:x=10:y=10"
                )
                subprocess.run([
                    ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=30:duration=2",
                    "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
                    "-t", "2", "-vf", vf,
                    "-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "23", "-b:v", "0",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
                    clip.name,
                ], check=True, cwd=tmp)

                subprocess.run([
                    ffmpeg, "-hide_banner", "-loglevel", "error",
                    "-hwaccel", "cuda", "-i", str(clip), "-f", "null", "-",
                ], check=True)

                dur_raw = subprocess.run([
                    ffprobe, "-v", "error", "-show_entries", "format=duration",
                    "-of", "default=nw=1:nk=1", str(clip),
                ], capture_output=True, text=True, check=True).stdout.strip()
                dur = float(dur_raw)
                if not (1.5 <= dur <= 2.5):
                    raise RuntimeError(f"unexpected smoke-test duration: {dur:.2f}s")
                print(f"[OK] GPU smoke test: h264_nvenc + drawtext + CUDA decode ({dur:.2f} s)")
        except Exception as exc:
            print(f"[FAIL] GPU smoke test: {exc}")
            ok = False

    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
