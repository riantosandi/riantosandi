# -*- mode: python ; coding: utf-8 -*-
# auto_subtitle.spec — PyInstaller spec for Auto Subtitle macOS arm64 release
#
# Build command:
#   pyinstaller auto_subtitle.spec --clean --noconfirm
#
# Prerequisites:
#   - Python 3.10+ (arm64)
#   - pip install PySide6 faster-whisper pyinstaller pyinstaller-hooks-contrib
#   - assets/bin/ffmpeg  (STATIC arm64 binary with libass — from evermeet.cx/ffmpeg)
#   - assets/bin/ffprobe (STATIC arm64 binary)
#   - assets/fonts/      (TTF/OTF font files)
#   - assets/icons/app_icon.icns

import os
import sys

# ── Project root ──────────────────────────────────────────────────────────────
# SPECPATH is the directory containing this .spec file (set by PyInstaller)
PROJECT_ROOT = SPECPATH

# ── faster-whisper assets ─────────────────────────────────────────────────────
import faster_whisper as _fw
_FW_ASSETS_SRC = os.path.join(os.path.dirname(_fw.__file__), "assets")

# ── Collect all PySide6 data/binaries (handles Qt plugins correctly) ──────────
from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_dynamic_libs

_pyside6_datas, _pyside6_binaries, _pyside6_hidden = collect_all("PySide6")

# ── Collect ctranslate2 (faster-whisper backend) ──────────────────────────────
_ct2_datas, _ct2_binaries, _ct2_hidden = collect_all("ctranslate2")

# ── Collect onnxruntime (VAD model inference) ─────────────────────────────────
_ort_datas, _ort_binaries, _ort_hidden = collect_all("onnxruntime")

# ── Collect tokenizers ────────────────────────────────────────────────────────
_tok_datas, _tok_binaries, _tok_hidden = collect_all("tokenizers")

block_cipher = None

a = Analysis(
    [os.path.join(PROJECT_ROOT, "auto_subtitle", "main.py")],
    pathex=[PROJECT_ROOT],
    binaries=[
        # Static ffmpeg binary — MUST be arm64 static with libass
        (os.path.join(PROJECT_ROOT, "assets", "bin", "ffmpeg"), "bin"),
        # Static ffprobe binary
        (os.path.join(PROJECT_ROOT, "assets", "bin", "ffprobe"), "bin"),
    ] + _pyside6_binaries + _ct2_binaries + _ort_binaries + _tok_binaries,
    datas=[
        # Bundled fonts — resolved via path_utils.get_fonts_dir()
        (os.path.join(PROJECT_ROOT, "assets", "fonts"), "assets/fonts"),
        # faster-whisper VAD model (silero_vad_v6.onnx)
        (_FW_ASSETS_SRC, "faster_whisper/assets"),
    ] + _pyside6_datas + _ct2_datas + _ort_datas + _tok_datas,
    hiddenimports=[
        # faster-whisper
        "faster_whisper",
        "faster_whisper.utils",
        "faster_whisper.audio",
        "faster_whisper.tokenizer",
        "faster_whisper.transcribe",
        "faster_whisper.vad",
        "faster_whisper.feature_extractor",
        # ctranslate2
        "ctranslate2",
        "ctranslate2.converters",
        # onnxruntime
        "onnxruntime",
        "onnxruntime.capi",
        "onnxruntime.capi.onnxruntime_inference_collection",
        # tokenizers
        "tokenizers",
        # huggingface_hub
        "huggingface_hub",
        "huggingface_hub.utils",
        # av (audio decoding)
        "av",
        "av.audio",
        "av.video",
        # PySide6
        "PySide6.QtCore",
        "PySide6.QtGui",
        "PySide6.QtWidgets",
        # auto_subtitle modules
        "auto_subtitle",
        "auto_subtitle.path_utils",
        "auto_subtitle.app_settings",
        "auto_subtitle.transcriber",
        "auto_subtitle.subtitle_writer",
        "auto_subtitle.burner",
        "auto_subtitle.ui",
        "auto_subtitle.ui.main_window",
        "auto_subtitle.ui.settings_dialog",
        "auto_subtitle.ui.worker",
    ] + _pyside6_hidden + _ct2_hidden + _ort_hidden + _tok_hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # Exclude unnecessary large packages
        "matplotlib",
        "numpy.testing",
        "scipy",
        "pandas",
        "PIL",
        "tkinter",
        "wx",
        "gtk",
        "IPython",
        "jupyter",
        "notebook",
        "pytest",
        "setuptools",
        "distutils",
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AutoSubtitle",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,                  # Do NOT use UPX — breaks macOS code signing
    console=False,              # NO terminal window on launch
    disable_windowed_traceback=False,
    argv_emulation=False,       # Must be False for PySide6 on macOS
    target_arch="arm64",        # Apple Silicon only
    codesign_identity=None,
    entitlements_file=None,
    icon=os.path.join(PROJECT_ROOT, "assets", "icons", "app_icon.icns"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="AutoSubtitle",
)

app = BUNDLE(
    coll,
    name="AutoSubtitle.app",
    icon=os.path.join(PROJECT_ROOT, "assets", "icons", "app_icon.icns"),
    bundle_identifier="com.autosubtitle.app",
    version="1.0.0",
    info_plist={
        # High-resolution display support
        "NSHighResolutionCapable": True,
        # Minimum macOS version (Monterey+)
        "LSMinimumSystemVersion": "12.0",
        # Version strings
        "CFBundleShortVersionString": "1.0.0",
        "CFBundleVersion": "1.0.0",
        # App category
        "LSApplicationCategoryType": "public.app-category.video",
        # Allow both light and dark mode
        "NSRequiresAquaSystemAppearance": False,
        # Document types (optional: allows opening video files from Finder)
        "CFBundleDocumentTypes": [
            {
                "CFBundleTypeName": "Video File",
                "CFBundleTypeRole": "Viewer",
                "LSItemContentTypes": [
                    "public.movie",
                    "public.mpeg-4",
                    "com.apple.quicktime-movie",
                ],
            }
        ],
        # Privacy descriptions (required for macOS 12+)
        "NSMicrophoneUsageDescription": "Auto Subtitle does not use the microphone.",
        # Disable App Transport Security (not needed — fully offline)
        "NSAppTransportSecurity": {
            "NSAllowsArbitraryLoads": False,
        },
    },
)
