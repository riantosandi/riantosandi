"""
app_settings.py — Application settings with safe defaults.

Uses QSettings for persistence. All keys have safe defaults to prevent
crashes on first launch or when legacy settings are missing keys.

IMPORTANT: font_weight is always present to prevent AttributeError.
"""

from PySide6.QtCore import QSettings

# All default values — must cover every key used in the app
DEFAULTS: dict = {
    "model_size": "base",
    "language": "auto",
    "font_name": "NotoSans-Regular",
    "font_size": 24,
    "font_weight": "normal",        # REQUIRED: prevents crash on first launch
    "font_color": "&H00FFFFFF",     # White (ASS format)
    "outline_color": "&H00000000",  # Black outline
    "outline_width": 2,
    "margin_v": 30,
    "subtitle_position": "bottom",
    "output_suffix": "_subtitled",
    "burn_preset": "fast",
    "burn_crf": 18,
}

# Type map for safe coercion of QSettings string values
_TYPE_MAP: dict = {
    "font_size": int,
    "outline_width": int,
    "margin_v": int,
    "burn_crf": int,
}


class AppSettings:
    """
    Thread-safe application settings wrapper.

    Usage:
        settings = AppSettings()
        model = settings.get("model_size")   # → "base"
        settings.set("font_size", 28)
    """

    def __init__(self) -> None:
        self._qs = QSettings("AutoSubtitle", "AutoSubtitle")

    def get(self, key: str):
        """
        Get a setting value with safe type coercion.

        Falls back to DEFAULTS[key] if the key is missing or the value
        cannot be coerced to the expected type.
        """
        default = DEFAULTS.get(key)
        raw = self._qs.value(key, default)

        # QSettings may return None even when a default is provided
        if raw is None:
            return default

        # Coerce to expected type if needed
        target_type = _TYPE_MAP.get(key)
        if target_type is not None:
            try:
                return target_type(raw)
            except (TypeError, ValueError):
                return default

        return raw

    def set(self, key: str, value) -> None:
        """Persist a setting value."""
        self._qs.setValue(key, value)

    def reset_to_defaults(self) -> None:
        """Reset all settings to factory defaults."""
        self._qs.clear()

    def all_defaults(self) -> dict:
        """Return a copy of all default values."""
        return dict(DEFAULTS)

    def as_dict(self) -> dict:
        """Return all current settings as a plain dict."""
        return {key: self.get(key) for key in DEFAULTS}
