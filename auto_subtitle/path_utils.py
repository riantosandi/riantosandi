"""
path_utils.py — Central runtime path resolver for Auto Subtitle.

All asset lookups (ffmpeg, fonts, faster-whisper assets) must go through
this module. When frozen by PyInstaller, sys._MEIPASS is used as the base.
In development, the project root is used.
"""

import sys
import os


def get_base_path() -> str:
    """
    Return the base path for all bundled assets.

    - When frozen (PyInstaller .app): returns sys._MEIPASS
    - When running in development: returns the project root directory
    """
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return sys._MEIPASS
    # In dev mode: this file is at auto_subtitle/path_utils.py
    # Project root is one level up
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_ffmpeg_path() -> str:
    """Return absolute path to the bundled static ffmpeg binary."""
    return os.path.join(get_base_path(), "bin", "ffmpeg")


def get_ffprobe_path() -> str:
    """Return absolute path to the bundled static ffprobe binary."""
    return os.path.join(get_base_path(), "bin", "ffprobe")


def get_fonts_dir() -> str:
    """Return absolute path to the bundled fonts directory."""
    return os.path.join(get_base_path(), "assets", "fonts")


def get_faster_whisper_assets_path() -> str:
    """Return absolute path to the faster-whisper assets directory (silero VAD model)."""
    return os.path.join(get_base_path(), "faster_whisper", "assets")


def get_app_icon_path() -> str:
    """Return absolute path to the app icon."""
    return os.path.join(get_base_path(), "assets", "icons", "app_icon.icns")


def ensure_executable(path: str) -> None:
    """Ensure a binary file has executable permissions."""
    if os.path.isfile(path) and not os.access(path, os.X_OK):
        os.chmod(path, 0o755)
