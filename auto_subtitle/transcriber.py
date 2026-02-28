"""
transcriber.py — faster-whisper transcription engine.

Handles:
- Patching faster_whisper.utils.get_assets_path() when frozen
- Loading WhisperModel with correct device/compute settings
- Returning structured segment list with start/end/text
- Progress callback support
"""

import os
import sys
import logging
from typing import Callable, Optional

logger = logging.getLogger(__name__)


def _patch_faster_whisper_assets() -> None:
    """
    Patch faster_whisper.utils.get_assets_path to resolve from sys._MEIPASS
    when running as a frozen PyInstaller app.

    This is required because faster-whisper's get_assets_path() uses
    importlib.resources which does not work correctly in frozen apps.
    The silero_vad_v6.onnx file must be found at runtime.
    """
    if not (getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS")):
        return  # Dev mode: no patch needed

    try:
        import faster_whisper.utils as fw_utils
        from auto_subtitle.path_utils import get_faster_whisper_assets_path

        assets_path = get_faster_whisper_assets_path()
        logger.debug("Patching faster_whisper assets path → %s", assets_path)

        # Replace the function with a lambda that returns our bundled path
        fw_utils.get_assets_path = lambda: assets_path

    except Exception as exc:
        logger.warning("Could not patch faster_whisper assets path: %s", exc)


def transcribe(
    video_path: str,
    model_size: str = "base",
    language: Optional[str] = None,
    progress_callback: Optional[Callable[[float, float], None]] = None,
) -> tuple[list[dict], object]:
    """
    Transcribe audio from a video file using faster-whisper.

    Args:
        video_path: Absolute path to the input video file.
        model_size: Whisper model size ("tiny", "base", "small", "medium", "large-v3").
        language: ISO 639-1 language code, or None for auto-detection.
        progress_callback: Optional callable(current_seconds, total_seconds).

    Returns:
        Tuple of (segments, transcription_info) where segments is a list of dicts:
            {"start": float, "end": float, "text": str}

    Raises:
        RuntimeError: If transcription fails.
        FileNotFoundError: If the video file does not exist.
    """
    if not os.path.isfile(video_path):
        raise FileNotFoundError(f"Video file not found: {video_path}")

    # Patch assets path before importing WhisperModel
    _patch_faster_whisper_assets()

    from faster_whisper import WhisperModel

    # Normalize language: "auto" → None (faster-whisper auto-detects when None)
    lang = None if (language is None or language == "auto") else language

    logger.info("Loading WhisperModel: size=%s, language=%s", model_size, lang or "auto")

    model = WhisperModel(
        model_size,
        device="cpu",
        compute_type="int8",  # Efficient on Apple Silicon CPU
    )

    logger.info("Starting transcription: %s", video_path)

    segments_iter, info = model.transcribe(
        video_path,
        language=lang,
        beam_size=5,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 500},
    )

    results: list[dict] = []
    total_duration = info.duration if info.duration > 0 else 1.0

    for seg in segments_iter:
        results.append(
            {
                "start": seg.start,
                "end": seg.end,
                "text": seg.text.strip(),
            }
        )
        if progress_callback is not None:
            try:
                progress_callback(seg.end, total_duration)
            except Exception:
                pass  # Never let callback errors abort transcription

    logger.info(
        "Transcription complete: %d segments, duration=%.1fs, language=%s",
        len(results),
        info.duration,
        info.language,
    )

    return results, info
