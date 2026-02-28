"""
burner.py — ffmpeg subtitle burn-in using the bundled static binary.

CRITICAL REQUIREMENTS:
- Uses ONLY the bundled static ffmpeg (no system ffmpeg, no Homebrew)
- Resolves ffmpeg path via path_utils.get_ffmpeg_path()
- Uses absolute paths for ass= and fontsdir= filter arguments
- Escapes colons in paths for ffmpeg filter syntax on macOS
- Ensures ffmpeg binary is executable before running
"""

import os
import subprocess
import logging
from typing import Optional, Callable

from auto_subtitle.path_utils import get_ffmpeg_path, get_fonts_dir, ensure_executable

logger = logging.getLogger(__name__)


def _escape_ffmpeg_filter_path(path: str) -> str:
    """
    Escape a file path for use inside an ffmpeg filter string.

    ffmpeg filter syntax uses ':' as a separator, so colons in paths
    must be escaped as '\\:'. Backslashes must also be escaped.
    On macOS, paths may contain spaces — wrap in single quotes.
    """
    # Normalize to forward slashes
    path = path.replace("\\", "/")
    # Escape colons (common in macOS paths like /Volumes/My:Drive)
    path = path.replace(":", "\\:")
    return path


def burn_subtitles(
    input_video: str,
    ass_file: str,
    output_video: str,
    progress_callback: Optional[Callable[[float], None]] = None,
) -> None:
    """
    Burn ASS subtitles into a video using the bundled static ffmpeg.

    Args:
        input_video: Absolute path to the input video file.
        ass_file: Absolute path to the .ass subtitle file.
        output_video: Absolute path for the output video file.
        progress_callback: Optional callable(percent: float) for progress updates.

    Raises:
        FileNotFoundError: If ffmpeg binary or input files are missing.
        RuntimeError: If ffmpeg exits with a non-zero return code.
    """
    ffmpeg = get_ffmpeg_path()
    fonts_dir = get_fonts_dir()

    # Validate ffmpeg binary
    if not os.path.isfile(ffmpeg):
        raise FileNotFoundError(
            f"Bundled static ffmpeg not found at: {ffmpeg}\n"
            "Please ensure assets/bin/ffmpeg is present and is a static arm64 binary."
        )

    # Ensure ffmpeg is executable (may lose permissions after extraction)
    ensure_executable(ffmpeg)

    # Validate input files
    if not os.path.isfile(input_video):
        raise FileNotFoundError(f"Input video not found: {input_video}")
    if not os.path.isfile(ass_file):
        raise FileNotFoundError(f"ASS subtitle file not found: {ass_file}")

    # Use absolute paths — NEVER relative paths in ffmpeg filters
    ass_abs = os.path.abspath(ass_file)
    fonts_abs = os.path.abspath(fonts_dir)

    # Escape paths for ffmpeg filter syntax
    ass_escaped = _escape_ffmpeg_filter_path(ass_abs)
    fonts_escaped = _escape_ffmpeg_filter_path(fonts_abs)

    # Build the ass filter with fontsdir
    # Format: ass='path/to/file.ass':fontsdir='path/to/fonts'
    vf_filter = f"ass='{ass_escaped}':fontsdir='{fonts_escaped}'"

    cmd = [
        ffmpeg,
        "-y",                       # Overwrite output without asking
        "-i", input_video,
        "-vf", vf_filter,
        "-c:a", "copy",             # Copy audio stream unchanged
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "18",
        "-pix_fmt", "yuv420p",      # Ensure broad compatibility
        output_video,
    ]

    logger.info("Running ffmpeg burn-in: %s", " ".join(cmd))

    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            # Use the current environment — ffmpeg is invoked by absolute path
            # so PATH modification is not needed
        )
        stdout, stderr = proc.communicate()
    except OSError as exc:
        raise RuntimeError(f"Failed to launch ffmpeg: {exc}") from exc

    if proc.returncode != 0:
        # Extract the most relevant error lines from stderr
        error_lines = [
            line for line in stderr.splitlines()
            if any(kw in line.lower() for kw in ["error", "invalid", "failed", "no such"])
        ]
        error_summary = "\n".join(error_lines[-10:]) if error_lines else stderr[-2000:]
        raise RuntimeError(
            f"ffmpeg exited with code {proc.returncode}:\n{error_summary}"
        )

    logger.info("ffmpeg burn-in complete: %s", output_video)
