"""Shared FFmpeg binary resolution, CUDA/NVENC fallback, and font helpers."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

DEFAULT_FONT = Path("C:/Windows/Fonts/msjh.ttc")


def find_binary(name: str) -> str:
    """Resolve an FFmpeg binary via env override, PATH, or ~/.local/bin."""
    env_var = f"SVEDIT_{name.upper()}"
    override = os.environ.get(env_var, "").strip()
    if override:
        resolved = shutil.which(override) or (override if Path(override).is_file() else None)
        if resolved:
            return resolved
        raise RuntimeError(f"{env_var}={override!r} does not point to an executable {name}")

    on_path = shutil.which(name)
    if on_path:
        return on_path

    exe = f"{name}.exe" if os.name == "nt" else name
    local_bin = Path.home() / ".local" / "bin" / exe
    if local_bin.is_file():
        return str(local_bin)

    raise RuntimeError(
        f"{name} not found on PATH or in {local_bin.parent}; "
        f"install FFmpeg or set {env_var}."
    )


def use_cpu(cli_cpu: bool = False) -> bool:
    """Return True when CPU mode is requested via CLI flag or SVEDIT_CPU."""
    return bool(cli_cpu) or os.environ.get("SVEDIT_CPU", "").strip().lower() in {"1", "true", "yes"}


def run_ffmpeg(gpu_args, cpu_args=None, *, cpu: bool = False, **kwargs):
    """Run ffmpeg with GPU args, falling back to CPU args if CUDA/NVENC fails."""
    ffmpeg = find_binary("ffmpeg")
    kwargs.setdefault("check", True)
    if cpu and cpu_args is not None:
        return subprocess.run([ffmpeg, *cpu_args], **kwargs)
    try:
        return subprocess.run([ffmpeg, *gpu_args], **kwargs)
    except subprocess.CalledProcessError:
        if cpu_args is None:
            raise
        print("[svedit] CUDA/NVENC failed, falling back to CPU...", file=sys.stderr)
        return subprocess.run([ffmpeg, *cpu_args], **kwargs)


def resolve_font() -> Path:
    """Return the configured drawtext font path."""
    override = os.environ.get("SVEDIT_FONT", "").strip()
    return Path(override) if override else DEFAULT_FONT


def escape_drawtext_path(path: Path | str) -> str:
    """Escape a Windows or POSIX file path for FFmpeg drawtext fontfile=..."""
    return str(path).replace("\\", "/").replace(":", "\\:")
