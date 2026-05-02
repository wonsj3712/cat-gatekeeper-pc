"""Pre-extract VP9-with-alpha webm into a PNG sequence with proper alpha.

Why: Qt's QGraphicsVideoItem and QVideoSink (FFmpeg backend, Qt 6.6 / 6.11)
strip the VP9 alpha channel and render an opaque rectangle. Pre-extracting
to PNG sequences via the bundled ffmpeg gives us bit-perfect alpha that we
can then paint with QPainter.drawImage().

Cache lives at: assets/_cache/<name>_h<height>/frame_NNNN.png
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Iterable

import imageio_ffmpeg

ASSETS = Path(__file__).resolve().parent.parent / "assets"
CACHE_ROOT = ASSETS / "_cache"


def _ffmpeg_exe() -> str:
    return imageio_ffmpeg.get_ffmpeg_exe()


def cache_dir(name: str, height: int) -> Path:
    return CACHE_ROOT / f"{name}_h{height}"


def is_cached(name: str, height: int) -> bool:
    d = cache_dir(name, height)
    if not d.is_dir():
        return False
    return any(d.glob("frame_*.png"))


def list_frames(name: str, height: int) -> list[Path]:
    d = cache_dir(name, height)
    return sorted(d.glob("frame_*.png"))


def extract(name: str, source: Path, height: int) -> list[Path]:
    """Decode `source` to RGBA PNG sequence in cache_dir(name, height).

    Idempotent: returns the existing frames if already cached.
    """
    out_dir = cache_dir(name, height)
    if is_cached(name, height):
        return list_frames(name, height)

    out_dir.mkdir(parents=True, exist_ok=True)
    pattern = str(out_dir / "frame_%04d.png")

    # libvpx-vp9 decoder honors the alpha plane; rgba forces 4 channels;
    # scale to target height keeping aspect ratio.
    cmd = [
        _ffmpeg_exe(), "-y",
        "-loglevel", "error",
        "-vcodec", "libvpx-vp9",
        "-i", str(source),
        "-pix_fmt", "rgba",
        "-vf", f"scale=-1:{height}:flags=lanczos",
        "-vsync", "0",
        pattern,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        # Clean up partial output
        for p in out_dir.glob("frame_*.png"):
            try:
                p.unlink()
            except OSError:
                pass
        raise RuntimeError(
            f"ffmpeg extraction failed for {source.name} "
            f"(rc={result.returncode}): {result.stderr.strip()[:500]}"
        )
    return list_frames(name, height)


def ensure_all(specs: Iterable[tuple[str, Path, int]]) -> dict[str, list[Path]]:
    """Extract every (name, source, height) tuple if missing. Returns
    a mapping from name -> sorted frame paths."""
    out: dict[str, list[Path]] = {}
    for name, source, height in specs:
        out[name] = extract(name, source, height)
    return out
