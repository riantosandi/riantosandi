"""
worker.py — QThread worker for transcription + subtitle burn-in.

Runs the entire pipeline in a background thread to keep the UI responsive.
Emits signals for progress, completion, and errors.

Pipeline:
  1. Transcribe audio → segments
  2. Write .ass subtitle file
  3. Burn subtitles into video with ffmpeg
"""

import os
import tempfile
import logging
from typing import Optional

from PySide6.QtCore import QThread, Signal

from auto_subtitle.app_settings import AppSettings
from auto_subtitle import transcriber, subtitle_writer, burner

logger = logging.getLogger(__name__)


class SubtitleWorker(QThread):
    """
    Background worker thread for the full subtitle pipeline.

    Signals:
        progress(int): Overall progress 0–100.
        status(str): Human-readable status message.
        finished(str): Emitted with output file path on success.
        error(str): Emitted with error message on failure.
    """

    progress = Signal(int)
    status = Signal(str)
    finished = Signal(str)
    error = Signal(str)

    def __init__(
        self,
        input_path: str,
        output_path: str,
        settings: AppSettings,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._input_path = input_path
        self._output_path = output_path
        self._settings = settings
        self._cancelled = False

    def cancel(self) -> None:
        """Request cancellation. The worker will stop at the next checkpoint."""
        self._cancelled = True
        self.requestInterruption()

    def run(self) -> None:
        """Execute the full pipeline. Called by QThread.start()."""
        ass_file: Optional[str] = None

        try:
            # ── Step 1: Transcription (0–60%) ──────────────────────────────
            self.status.emit("Transcribing audio…")
            self.progress.emit(2)

            model_size = self._settings.get("model_size")
            language = self._settings.get("language")

            def transcription_progress(current: float, total: float) -> None:
                if self._cancelled:
                    return
                pct = int(min(current / max(total, 1.0), 1.0) * 60)
                self.progress.emit(pct)

            if self._cancelled:
                return

            segments, info = transcriber.transcribe(
                self._input_path,
                model_size=model_size,
                language=language,
                progress_callback=transcription_progress,
            )

            if self._cancelled:
                return

            if not segments:
                self.error.emit(
                    "No speech detected in the video.\n"
                    "Try a different model size or check the audio track."
                )
                return

            self.progress.emit(62)
            self.status.emit(f"Transcription complete — {len(segments)} segments")

            # ── Step 2: Write ASS subtitle file (60–70%) ───────────────────
            self.status.emit("Writing subtitle file…")

            # Write .ass next to the output file
            output_dir = os.path.dirname(os.path.abspath(self._output_path))
            base_name = os.path.splitext(os.path.basename(self._output_path))[0]
            ass_file = os.path.join(output_dir, f"{base_name}.ass")

            subtitle_writer.write_ass(segments, ass_file, self._settings)
            self.progress.emit(70)

            if self._cancelled:
                return

            # ── Step 3: Burn subtitles with ffmpeg (70–98%) ────────────────
            self.status.emit("Burning subtitles into video…")

            burner.burn_subtitles(
                self._input_path,
                ass_file,
                self._output_path,
            )

            self.progress.emit(100)
            self.status.emit("Done!")
            self.finished.emit(self._output_path)

        except FileNotFoundError as exc:
            logger.error("File not found: %s", exc)
            self.error.emit(f"File not found:\n{exc}")

        except RuntimeError as exc:
            logger.error("Runtime error: %s", exc)
            self.error.emit(str(exc))

        except Exception as exc:
            logger.exception("Unexpected error in worker")
            self.error.emit(f"Unexpected error:\n{type(exc).__name__}: {exc}")

        finally:
            # Clean up temporary .ass file on error/cancel
            # (keep it on success for debugging if needed)
            pass
