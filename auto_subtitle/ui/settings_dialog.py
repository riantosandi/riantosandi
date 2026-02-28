"""
settings_dialog.py — Application settings dialog.

Provides a clean modal dialog for configuring subtitle appearance and
processing options. All changes are saved immediately to QSettings.
"""

import os
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QComboBox,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont

from auto_subtitle.app_settings import AppSettings
from auto_subtitle.path_utils import get_fonts_dir


def _get_bundled_font_names() -> list[str]:
    """Return list of font names from the bundled fonts directory."""
    fonts_dir = get_fonts_dir()
    names = []
    if os.path.isdir(fonts_dir):
        for fname in sorted(os.listdir(fonts_dir)):
            if fname.lower().endswith((".ttf", ".otf")):
                # Strip extension for display name
                names.append(os.path.splitext(fname)[0])
    if not names:
        names = ["NotoSans-Regular", "NotoSans-Bold"]
    return names


class SettingsDialog(QDialog):
    """
    Modal settings dialog.

    Usage:
        dlg = SettingsDialog(settings, parent=self)
        if dlg.exec() == QDialog.Accepted:
            # Settings already saved
            pass
    """

    def __init__(self, settings: AppSettings, parent=None) -> None:
        super().__init__(parent)
        self._settings = settings
        self.setWindowTitle("Settings")
        self.setMinimumWidth(420)
        self.setModal(True)
        self._build_ui()
        self._load_values()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(20, 20, 20, 20)

        # ── Subtitle Appearance ────────────────────────────────────────────
        appearance_group = QGroupBox("Subtitle Appearance")
        appearance_form = QFormLayout(appearance_group)
        appearance_form.setSpacing(10)

        self._font_name_combo = QComboBox()
        self._font_name_combo.addItems(_get_bundled_font_names())
        appearance_form.addRow("Font:", self._font_name_combo)

        self._font_size_spin = QSpinBox()
        self._font_size_spin.setRange(8, 120)
        self._font_size_spin.setSuffix(" pt")
        appearance_form.addRow("Font Size:", self._font_size_spin)

        self._font_weight_combo = QComboBox()
        self._font_weight_combo.addItems(["normal", "bold"])
        appearance_form.addRow("Font Weight:", self._font_weight_combo)

        self._font_color_edit = QLineEdit()
        self._font_color_edit.setPlaceholderText("&H00FFFFFF")
        self._font_color_edit.setToolTip(
            "ASS color format: &HAABBGGRR\n"
            "White = &H00FFFFFF\n"
            "Yellow = &H0000FFFF"
        )
        appearance_form.addRow("Font Color (ASS):", self._font_color_edit)

        self._outline_color_edit = QLineEdit()
        self._outline_color_edit.setPlaceholderText("&H00000000")
        appearance_form.addRow("Outline Color (ASS):", self._outline_color_edit)

        self._outline_width_spin = QSpinBox()
        self._outline_width_spin.setRange(0, 10)
        appearance_form.addRow("Outline Width:", self._outline_width_spin)

        self._margin_v_spin = QSpinBox()
        self._margin_v_spin.setRange(0, 200)
        self._margin_v_spin.setSuffix(" px")
        appearance_form.addRow("Bottom Margin:", self._margin_v_spin)

        layout.addWidget(appearance_group)

        # ── Processing Options ─────────────────────────────────────────────
        processing_group = QGroupBox("Processing")
        processing_form = QFormLayout(processing_group)
        processing_form.setSpacing(10)

        self._output_suffix_edit = QLineEdit()
        self._output_suffix_edit.setPlaceholderText("_subtitled")
        processing_form.addRow("Output Suffix:", self._output_suffix_edit)

        layout.addWidget(processing_group)

        # ── Buttons ────────────────────────────────────────────────────────
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _load_values(self) -> None:
        """Load current settings into UI controls."""
        s = self._settings

        font_name = s.get("font_name")
        idx = self._font_name_combo.findText(font_name)
        if idx >= 0:
            self._font_name_combo.setCurrentIndex(idx)

        self._font_size_spin.setValue(s.get("font_size"))

        fw = s.get("font_weight")
        fw_idx = self._font_weight_combo.findText(str(fw).lower())
        if fw_idx >= 0:
            self._font_weight_combo.setCurrentIndex(fw_idx)

        self._font_color_edit.setText(s.get("font_color"))
        self._outline_color_edit.setText(s.get("outline_color"))
        self._outline_width_spin.setValue(s.get("outline_width"))
        self._margin_v_spin.setValue(s.get("margin_v"))
        self._output_suffix_edit.setText(s.get("output_suffix"))

    def _save_and_accept(self) -> None:
        """Save all settings and close the dialog."""
        s = self._settings
        s.set("font_name", self._font_name_combo.currentText())
        s.set("font_size", self._font_size_spin.value())
        s.set("font_weight", self._font_weight_combo.currentText())
        s.set("font_color", self._font_color_edit.text().strip() or "&H00FFFFFF")
        s.set("outline_color", self._outline_color_edit.text().strip() or "&H00000000")
        s.set("outline_width", self._outline_width_spin.value())
        s.set("margin_v", self._margin_v_spin.value())
        s.set("output_suffix", self._output_suffix_edit.text().strip() or "_subtitled")
        self.accept()
