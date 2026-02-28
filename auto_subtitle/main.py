"""
main.py — Application entry point for Auto Subtitle.

This is the script referenced by PyInstaller as the entry point.
It bootstraps the QApplication and shows the main window.

IMPORTANT:
- console=False in the spec means no terminal window on macOS
- All logging goes to ~/Library/Logs/AutoSubtitle/app.log when frozen
- In dev mode, logging goes to stdout
"""

import sys
import os
import logging


def _setup_logging() -> None:
    """Configure logging for both dev and frozen modes."""
    if getattr(sys, "frozen", False):
        # Frozen: log to ~/Library/Logs/AutoSubtitle/
        log_dir = os.path.expanduser("~/Library/Logs/AutoSubtitle")
        os.makedirs(log_dir, exist_ok=True)
        log_file = os.path.join(log_dir, "app.log")
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            handlers=[
                logging.FileHandler(log_file, encoding="utf-8"),
            ],
        )
    else:
        # Dev mode: log to stdout
        logging.basicConfig(
            level=logging.DEBUG,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            handlers=[logging.StreamHandler(sys.stdout)],
        )


def main() -> int:
    _setup_logging()
    logger = logging.getLogger(__name__)
    logger.info("Auto Subtitle starting up")

    # Must import PySide6 after logging is set up
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont

    # Enable high-DPI support
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("Auto Subtitle")
    app.setOrganizationName("AutoSubtitle")
    app.setOrganizationDomain("com.autosubtitle.app")
    app.setApplicationVersion("1.0.0")

    # Set default font
    font = QFont("SF Pro Text", 13)
    font.setStyleHint(QFont.StyleHint.SansSerif)
    app.setFont(font)

    from auto_subtitle.app_settings import AppSettings
    from auto_subtitle.ui.main_window import MainWindow

    settings = AppSettings()
    window = MainWindow(settings)
    window.show()

    logger.info("Main window shown")
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
