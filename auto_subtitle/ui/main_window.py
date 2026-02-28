"""
main_window.py — Production-ready main application window.

Features:
- File picker with drag-and-drop support
- Model and language selectors
- Start / Cancel buttons
- Progress bar with percentage
- Status label
- Error dialog (readable, not raw tracebacks)
- All controls disabled during processing
- Prevents double execution
- No debug logs in UI
- No console window
"""

import os
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QProgressBar,
    QComboBox,
    QFileDialog,
    QMessageBox,
    QFrame,
    QSizePolicy,
    QMenuBar,
    QMenu,
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QAction, QFont, QColor, QPalette

from auto_subtitle.app_settings import AppSettings
from auto_subtitle.ui.worker import SubtitleWorker
from auto_subtitle.ui.settings_dialog import SettingsDialog

# Whisper model options
_MODELS = [
    ("tiny", "Tiny (fastest, lower accuracy)"),
    ("base", "Base (recommended)"),
    ("small", "Small (better accuracy)"),
    ("medium", "Medium (high accuracy)"),
    ("large-v3", "Large v3 (best accuracy, slow)"),
]

# Language options
_LANGUAGES = [
    ("auto", "Auto-detect"),
    ("en", "English"),
    ("zh", "Chinese"),
    ("ja", "Japanese"),
    ("ko", "Korean"),
    ("es", "Spanish"),
    ("fr", "French"),
    ("de", "German"),
    ("it", "Italian"),
    ("pt", "Portuguese"),
    ("ru", "Russian"),
    ("ar", "Arabic"),
    ("hi", "Hindi"),
    ("nl", "Dutch"),
    ("pl", "Polish"),
    ("tr", "Turkish"),
    ("vi", "Vietnamese"),
    ("id", "Indonesian"),
    ("th", "Thai"),
    ("sv", "Swedish"),
    ("uk", "Ukrainian"),
]

_STYLESHEET = """
QMainWindow {
    background-color: #1e1e2e;
}
QWidget#central {
    background-color: #1e1e2e;
}
QLabel#title {
    color: #cdd6f4;
    font-size: 22px;
    font-weight: bold;
}
QLabel#subtitle {
    color: #a6adc8;
    font-size: 13px;
}
QLabel#drop_zone {
    background-color: #313244;
    border: 2px dashed #585b70;
    border-radius: 10px;
    color: #a6adc8;
    font-size: 14px;
    padding: 30px;
}
QLabel#drop_zone[drag_active="true"] {
    border-color: #89b4fa;
    background-color: #363654;
    color: #89b4fa;
}
QLabel#file_label {
    color: #cdd6f4;
    font-size: 13px;
    padding: 4px 0;
}
QPushButton#browse_btn {
    background-color: #45475a;
    color: #cdd6f4;
    border: none;
    border-radius: 6px;
    padding: 8px 18px;
    font-size: 13px;
}
QPushButton#browse_btn:hover {
    background-color: #585b70;
}
QPushButton#browse_btn:pressed {
    background-color: #313244;
}
QComboBox {
    background-color: #313244;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 13px;
    min-height: 28px;
}
QComboBox::drop-down {
    border: none;
    width: 24px;
}
QComboBox QAbstractItemView {
    background-color: #313244;
    color: #cdd6f4;
    selection-background-color: #45475a;
    border: 1px solid #45475a;
}
QLabel#form_label {
    color: #a6adc8;
    font-size: 13px;
    min-width: 80px;
}
QPushButton#start_btn {
    background-color: #89b4fa;
    color: #1e1e2e;
    border: none;
    border-radius: 8px;
    padding: 12px 32px;
    font-size: 15px;
    font-weight: bold;
    min-width: 140px;
}
QPushButton#start_btn:hover {
    background-color: #b4d0ff;
}
QPushButton#start_btn:pressed {
    background-color: #74a8f5;
}
QPushButton#start_btn:disabled {
    background-color: #45475a;
    color: #6c7086;
}
QPushButton#cancel_btn {
    background-color: #f38ba8;
    color: #1e1e2e;
    border: none;
    border-radius: 8px;
    padding: 12px 32px;
    font-size: 15px;
    font-weight: bold;
    min-width: 140px;
}
QPushButton#cancel_btn:hover {
    background-color: #f5a3b8;
}
QPushButton#cancel_btn:pressed {
    background-color: #e07090;
}
QPushButton#cancel_btn:disabled {
    background-color: #45475a;
    color: #6c7086;
}
QProgressBar {
    background-color: #313244;
    border: none;
    border-radius: 6px;
    height: 12px;
    text-align: center;
    color: #cdd6f4;
    font-size: 11px;
}
QProgressBar::chunk {
    background-color: #89b4fa;
    border-radius: 6px;
}
QLabel#status_label {
    color: #a6adc8;
    font-size: 12px;
    padding: 2px 0;
}
QMenuBar {
    background-color: #181825;
    color: #cdd6f4;
    font-size: 13px;
}
QMenuBar::item:selected {
    background-color: #313244;
}
QMenu {
    background-color: #313244;
    color: #cdd6f4;
    border: 1px solid #45475a;
}
QMenu::item:selected {
    background-color: #45475a;
}
"""


class DropZoneLabel(QLabel):
    """A QLabel that accepts drag-and-drop of video files."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("drop_zone")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setText("Drop a video file here\nor click Browse")
        self.setAcceptDrops(True)
        self._on_file_dropped = None

    def set_file_dropped_callback(self, callback):
        self._on_file_dropped = callback

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if urls and self._is_video_file(urls[0].toLocalFile()):
                event.acceptProposedAction()
                self.setProperty("drag_active", "true")
                self.style().unpolish(self)
                self.style().polish(self)
                return
        event.ignore()

    def dragLeaveEvent(self, event) -> None:
        self.setProperty("drag_active", "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def dropEvent(self, event: QDropEvent) -> None:
        self.setProperty("drag_active", "false")
        self.style().unpolish(self)
        self.style().polish(self)
        urls = event.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            if self._is_video_file(path) and self._on_file_dropped:
                self._on_file_dropped(path)

    @staticmethod
    def _is_video_file(path: str) -> bool:
        ext = os.path.splitext(path)[1].lower()
        return ext in {".mp4", ".mov", ".mkv", ".avi", ".m4v", ".webm", ".flv", ".wmv"}


class MainWindow(QMainWindow):
    """
    Main application window for Auto Subtitle.
    """

    def __init__(self, settings: AppSettings) -> None:
        super().__init__()
        self._settings = settings
        self._worker: SubtitleWorker | None = None
        self._input_path: str = ""

        self.setWindowTitle("Auto Subtitle")
        self.setMinimumSize(QSize(560, 520))
        self.resize(620, 580)
        self.setStyleSheet(_STYLESHEET)

        self._build_menu()
        self._build_ui()

    def _build_menu(self) -> None:
        menubar = self.menuBar()

        # File menu
        file_menu = menubar.addMenu("File")
        open_action = QAction("Open Video…", self)
        open_action.setShortcut("Cmd+O")
        open_action.triggered.connect(self._browse_file)
        file_menu.addAction(open_action)
        file_menu.addSeparator()
        quit_action = QAction("Quit", self)
        quit_action.setShortcut("Cmd+Q")
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        # Edit menu
        edit_menu = menubar.addMenu("Edit")
        settings_action = QAction("Settings…", self)
        settings_action.setShortcut("Cmd+,")
        settings_action.triggered.connect(self._open_settings)
        edit_menu.addAction(settings_action)

    def _build_ui(self) -> None:
        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(18)

        # ── Header ─────────────────────────────────────────────────────────
        title = QLabel("Auto Subtitle")
        title.setObjectName("title")
        subtitle = QLabel("Offline AI subtitle generation for macOS")
        subtitle.setObjectName("subtitle")
        root.addWidget(title)
        root.addWidget(subtitle)

        # ── Drop Zone ──────────────────────────────────────────────────────
        self._drop_zone = DropZoneLabel()
        self._drop_zone.setMinimumHeight(110)
        self._drop_zone.set_file_dropped_callback(self._set_input_file)
        root.addWidget(self._drop_zone)

        # ── File row ───────────────────────────────────────────────────────
        file_row = QHBoxLayout()
        self._file_label = QLabel("No file selected")
        self._file_label.setObjectName("file_label")
        self._file_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        browse_btn = QPushButton("Browse…")
        browse_btn.setObjectName("browse_btn")
        browse_btn.clicked.connect(self._browse_file)
        file_row.addWidget(self._file_label)
        file_row.addWidget(browse_btn)
        root.addLayout(file_row)

        # ── Options row ────────────────────────────────────────────────────
        options_row = QHBoxLayout()
        options_row.setSpacing(16)

        model_label = QLabel("Model:")
        model_label.setObjectName("form_label")
        self._model_combo = QComboBox()
        for code, label in _MODELS:
            self._model_combo.addItem(label, code)
        # Set default from settings
        default_model = self._settings.get("model_size")
        for i in range(self._model_combo.count()):
            if self._model_combo.itemData(i) == default_model:
                self._model_combo.setCurrentIndex(i)
                break

        lang_label = QLabel("Language:")
        lang_label.setObjectName("form_label")
        self._lang_combo = QComboBox()
        for code, label in _LANGUAGES:
            self._lang_combo.addItem(label, code)
        default_lang = self._settings.get("language")
        for i in range(self._lang_combo.count()):
            if self._lang_combo.itemData(i) == default_lang:
                self._lang_combo.setCurrentIndex(i)
                break

        options_row.addWidget(model_label)
        options_row.addWidget(self._model_combo, stretch=2)
        options_row.addWidget(lang_label)
        options_row.addWidget(self._lang_combo, stretch=1)
        root.addLayout(options_row)

        # ── Separator ──────────────────────────────────────────────────────
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color: #45475a;")
        root.addWidget(sep)

        # ── Progress bar ───────────────────────────────────────────────────
        self._progress_bar = QProgressBar()
        self._progress_bar.setRange(0, 100)
        self._progress_bar.setValue(0)
        self._progress_bar.setTextVisible(True)
        self._progress_bar.setFormat("%p%")
        root.addWidget(self._progress_bar)

        # ── Status label ───────────────────────────────────────────────────
        self._status_label = QLabel("Ready")
        self._status_label.setObjectName("status_label")
        root.addWidget(self._status_label)

        # ── Action buttons ─────────────────────────────────────────────────
        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)
        btn_row.addStretch()

        self._start_btn = QPushButton("Start")
        self._start_btn.setObjectName("start_btn")
        self._start_btn.clicked.connect(self._start_processing)

        self._cancel_btn = QPushButton("Cancel")
        self._cancel_btn.setObjectName("cancel_btn")
        self._cancel_btn.setEnabled(False)
        self._cancel_btn.clicked.connect(self._cancel_processing)

        btn_row.addWidget(self._start_btn)
        btn_row.addWidget(self._cancel_btn)
        root.addLayout(btn_row)

        root.addStretch()

    # ── File handling ──────────────────────────────────────────────────────

    def _browse_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open Video File",
            os.path.expanduser("~/Movies"),
            "Video Files (*.mp4 *.mov *.mkv *.avi *.m4v *.webm *.flv *.wmv);;All Files (*)",
        )
        if path:
            self._set_input_file(path)

    def _set_input_file(self, path: str) -> None:
        self._input_path = path
        name = os.path.basename(path)
        self._file_label.setText(name)
        self._drop_zone.setText(f"📹  {name}")
        self._status_label.setText("Ready")
        self._progress_bar.setValue(0)

    # ── Processing ─────────────────────────────────────────────────────────

    def _start_processing(self) -> None:
        if not self._input_path:
            QMessageBox.warning(self, "No File Selected", "Please select a video file first.")
            return

        if not os.path.isfile(self._input_path):
            QMessageBox.critical(self, "File Not Found", f"File no longer exists:\n{self._input_path}")
            return

        # Prevent double execution
        if self._worker is not None and self._worker.isRunning():
            return

        # Save current model/language selections to settings
        self._settings.set("model_size", self._model_combo.currentData())
        self._settings.set("language", self._lang_combo.currentData())

        # Build output path
        suffix = self._settings.get("output_suffix")
        base, ext = os.path.splitext(self._input_path)
        output_path = f"{base}{suffix}{ext}"

        # Disable controls during processing
        self._set_controls_enabled(False)
        self._cancel_btn.setEnabled(True)
        self._progress_bar.setValue(0)
        self._status_label.setText("Starting…")

        # Create and start worker
        self._worker = SubtitleWorker(
            self._input_path,
            output_path,
            self._settings,
            parent=self,
        )
        self._worker.progress.connect(self._on_progress)
        self._worker.status.connect(self._on_status)
        self._worker.finished.connect(self._on_finished)
        self._worker.error.connect(self._on_error)
        self._worker.start()

    def _cancel_processing(self) -> None:
        if self._worker and self._worker.isRunning():
            self._worker.cancel()
            self._status_label.setText("Cancelling…")
            self._cancel_btn.setEnabled(False)
            self._worker.wait(3000)  # Wait up to 3s
        self._reset_ui()

    def _set_controls_enabled(self, enabled: bool) -> None:
        self._start_btn.setEnabled(enabled)
        self._model_combo.setEnabled(enabled)
        self._lang_combo.setEnabled(enabled)

    def _reset_ui(self) -> None:
        self._set_controls_enabled(True)
        self._cancel_btn.setEnabled(False)
        self._progress_bar.setValue(0)

    # ── Worker signal handlers ─────────────────────────────────────────────

    def _on_progress(self, value: int) -> None:
        self._progress_bar.setValue(value)

    def _on_status(self, message: str) -> None:
        self._status_label.setText(message)

    def _on_finished(self, output_path: str) -> None:
        self._reset_ui()
        self._status_label.setText(f"Saved: {os.path.basename(output_path)}")
        QMessageBox.information(
            self,
            "Done!",
            f"Subtitles burned successfully.\n\nOutput file:\n{output_path}",
        )

    def _on_error(self, message: str) -> None:
        self._reset_ui()
        self._status_label.setText("Error — see dialog")
        err_box = QMessageBox(self)
        err_box.setWindowTitle("Processing Error")
        err_box.setIcon(QMessageBox.Icon.Critical)
        err_box.setText("An error occurred during processing.")
        err_box.setDetailedText(message)
        err_box.setStandardButtons(QMessageBox.StandardButton.Ok)
        err_box.exec()

    # ── Settings ───────────────────────────────────────────────────────────

    def _open_settings(self) -> None:
        dlg = SettingsDialog(self._settings, parent=self)
        dlg.exec()

    # ── Window close ───────────────────────────────────────────────────────

    def closeEvent(self, event) -> None:
        if self._worker and self._worker.isRunning():
            reply = QMessageBox.question(
                self,
                "Processing in Progress",
                "Processing is still running. Quit anyway?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply == QMessageBox.StandardButton.No:
                event.ignore()
                return
            self._worker.cancel()
            self._worker.wait(3000)
        event.accept()
