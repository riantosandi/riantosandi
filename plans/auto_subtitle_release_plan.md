# Auto Subtitle v1 → Production macOS DMG Release Plan

## Overview

This document is the complete engineering plan for turning "Auto Subtitle v1" into a production-ready macOS Apple Silicon `.dmg` application. The workspace is currently empty — we are building the entire project from scratch.

---

## Project Directory Structure

```
auto_subtitle_project/
├── auto_subtitle/
│   ├── __init__.py
│   ├── main.py                  # Entry point (QApplication bootstrap)
│   ├── app_settings.py          # AppSettings with font_weight, safe defaults
│   ├── transcriber.py           # faster-whisper transcription engine
│   ├── subtitle_writer.py       # ASS subtitle generation
│   ├── burner.py                # ffmpeg burn-in logic
│   ├── path_utils.py            # sys._MEIPASS / runtime path resolution
│   └── ui/
│       ├── __init__.py
│       ├── main_window.py       # Main PySide6 window
│       ├── settings_dialog.py   # Settings dialog
│       └── progress_widget.py   # Progress bar widget
├── assets/
│   ├── fonts/
│   │   ├── NotoSans-Regular.ttf
│   │   ├── NotoSans-Bold.ttf
│   │   └── (other bundled fonts)
│   ├── icons/
│   │   └── app_icon.icns        # macOS app icon
│   └── bin/
│       ├── ffmpeg               # STATIC arm64 ffmpeg binary (libass included)
│       └── ffprobe              # STATIC arm64 ffprobe binary
├── auto_subtitle.spec           # PyInstaller spec
├── build_dmg.sh                 # DMG creation script
├── requirements.txt
└── README.md
```

---

## Phase 1: Core Python Modules

### `auto_subtitle/path_utils.py`

Central runtime path resolver. All asset lookups go through this module.

```python
import sys
import os

def get_base_path() -> str:
    """Return base path: _MEIPASS when frozen, project root when dev."""
    if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
        return sys._MEIPASS
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def get_ffmpeg_path() -> str:
    return os.path.join(get_base_path(), 'bin', 'ffmpeg')

def get_ffprobe_path() -> str:
    return os.path.join(get_base_path(), 'bin', 'ffprobe')

def get_fonts_dir() -> str:
    return os.path.join(get_base_path(), 'assets', 'fonts')

def get_faster_whisper_assets_path() -> str:
    return os.path.join(get_base_path(), 'faster_whisper', 'assets')
```

### `auto_subtitle/app_settings.py`

QSettings wrapper with safe defaults and `font_weight` support.

```python
from PySide6.QtCore import QSettings

DEFAULTS = {
    "model_size": "base",
    "language": "auto",
    "font_name": "NotoSans-Regular",
    "font_size": 24,
    "font_weight": "normal",       # REQUIRED: prevents crash on first launch
    "font_color": "&H00FFFFFF",
    "outline_color": "&H00000000",
    "outline_width": 2,
    "margin_v": 30,
    "subtitle_position": "bottom",
    "output_suffix": "_subtitled",
}

class AppSettings:
    def __init__(self):
        self._qs = QSettings("AutoSubtitle", "AutoSubtitle")

    def get(self, key: str):
        val = self._qs.value(key, DEFAULTS.get(key))
        # Safe type coercion for legacy QSettings string values
        default = DEFAULTS.get(key)
        if isinstance(default, int):
            try:
                return int(val)
            except (TypeError, ValueError):
                return default
        return val if val is not None else default

    def set(self, key: str, value):
        self._qs.setValue(key, value)

    def all_defaults(self) -> dict:
        return dict(DEFAULTS)
```

### `auto_subtitle/transcriber.py`

faster-whisper transcription with patched asset path.

```python
import os
import sys
from faster_whisper import WhisperModel
from auto_subtitle.path_utils import get_faster_whisper_assets_path

def _patch_faster_whisper_assets():
    """Patch faster_whisper.utils.get_assets_path to resolve from _MEIPASS."""
    if getattr(sys, 'frozen', False):
        import faster_whisper.utils as fw_utils
        assets_path = get_faster_whisper_assets_path()
        fw_utils.get_assets_path = lambda: assets_path

def transcribe(video_path: str, model_size: str = "base",
               language: str = None, progress_callback=None):
    _patch_faster_whisper_assets()
    lang = None if language == "auto" else language
    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    segments, info = model.transcribe(
        video_path,
        language=lang,
        beam_size=5,
        vad_filter=True,
    )
    results = []
    for seg in segments:
        results.append({
            "start": seg.start,
            "end": seg.end,
            "text": seg.text.strip(),
        })
        if progress_callback:
            progress_callback(seg.end, info.duration)
    return results, info
```

### `auto_subtitle/subtitle_writer.py`

ASS subtitle file generator.

```python
import os
from auto_subtitle.app_settings import AppSettings
from auto_subtitle.path_utils import get_fonts_dir

ASS_HEADER = """\
[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},{font_size},{font_color},{outline_color},&H00000000,{bold},0,0,0,100,100,0,0,1,{outline_width},0,2,10,10,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

def _seconds_to_ass_time(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = int((seconds - int(seconds)) * 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

def write_ass(segments: list, output_path: str, settings: AppSettings) -> str:
    font_name = settings.get("font_name")
    font_size = settings.get("font_size")
    font_weight = settings.get("font_weight")
    font_color = settings.get("font_color")
    outline_color = settings.get("outline_color")
    outline_width = settings.get("outline_width")
    margin_v = settings.get("margin_v")
    bold = 1 if font_weight == "bold" else 0

    header = ASS_HEADER.format(
        font_name=font_name,
        font_size=font_size,
        font_color=font_color,
        outline_color=outline_color,
        bold=bold,
        outline_width=outline_width,
        margin_v=margin_v,
    )

    lines = [header]
    for seg in segments:
        start = _seconds_to_ass_time(seg["start"])
        end = _seconds_to_ass_time(seg["end"])
        text = seg["text"].replace("\n", "\\N")
        lines.append(f"Dialogue: 0,{start},{end},Default,,0,0,0,,{text}\n")

    with open(output_path, "w", encoding="utf-8") as f:
        f.writelines(lines)

    return output_path
```

### `auto_subtitle/burner.py`

ffmpeg subtitle burn-in using static binary.

```python
import os
import subprocess
import shlex
from auto_subtitle.path_utils import get_ffmpeg_path, get_fonts_dir

def burn_subtitles(
    input_video: str,
    ass_file: str,
    output_video: str,
    progress_callback=None,
) -> None:
    ffmpeg = get_ffmpeg_path()
    fonts_dir = get_fonts_dir()

    if not os.path.isfile(ffmpeg):
        raise FileNotFoundError(f"Static ffmpeg not found at: {ffmpeg}")
    if not os.access(ffmpeg, os.X_OK):
        os.chmod(ffmpeg, 0o755)

    # Use absolute paths — no relative paths allowed
    ass_abs = os.path.abspath(ass_file)
    fonts_abs = os.path.abspath(fonts_dir)

    # Escape colons for ffmpeg filter syntax on macOS
    ass_escaped = ass_abs.replace("\\", "/").replace(":", "\\:")
    fonts_escaped = fonts_abs.replace("\\", "/").replace(":", "\\:")

    vf_filter = f"ass='{ass_escaped}':fontsdir='{fonts_escaped}'"

    cmd = [
        ffmpeg,
        "-y",
        "-i", input_video,
        "-vf", vf_filter,
        "-c:a", "copy",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "18",
        output_video,
    ]

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    _, stderr = proc.communicate()

    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed:\n{stderr}")
```

---

## Phase 2: PySide6 UI

### `auto_subtitle/ui/main_window.py`

Production-ready main window with:
- File picker (drag-and-drop + button)
- Model selector
- Language selector
- Start / Cancel buttons
- Progress bar
- Status label
- Error dialog
- Controls disabled during processing
- No debug logs in UI

Key design decisions:
- `QThread` worker for transcription + burn-in (never block UI thread)
- `QProgressBar` with percentage
- `QMessageBox` for errors (readable, not raw tracebacks)
- All controls disabled while worker is running
- Cancel button terminates worker thread cleanly

### `auto_subtitle/ui/settings_dialog.py`

Settings dialog covering:
- Font name (dropdown of bundled fonts)
- Font size (spinbox)
- Font weight (normal/bold)
- Font color
- Outline color / width
- Margin V
- Output suffix

---

## Phase 3: Static ffmpeg Requirement

### Why Static

The app must work on a clean Mac with no Homebrew. Dynamic ffmpeg from Homebrew links against:
- `/opt/homebrew/lib/libass.dylib`
- `/opt/homebrew/lib/libfreetype.dylib`
- `/opt/homebrew/lib/libfontconfig.dylib`
- etc.

These will not exist on a clean machine → crash.

### Source for Static arm64 ffmpeg with libass

**Recommended source:** [https://evermeet.cx/ffmpeg/](https://evermeet.cx/ffmpeg/)

- Provides static macOS arm64 builds
- Includes libass, libfreetype, libfontconfig compiled in
- No external dylib dependencies
- Single binary, ~80MB

**Verification command:**
```bash
otool -L assets/bin/ffmpeg
# Expected output: only /usr/lib/libSystem.B.dylib and /usr/lib/libiconv.dylib
# NO /opt/homebrew references
```

**Test libass support:**
```bash
assets/bin/ffmpeg -filters 2>&1 | grep ass
# Must show: ass, subtitles
```

### Placement

```
assets/bin/ffmpeg    (chmod +x)
assets/bin/ffprobe   (chmod +x)
```

---

## Phase 4: faster-whisper Assets

### silero_vad_v6.onnx

faster-whisper uses `silero_vad_v6.onnx` for VAD filtering. When frozen, `get_assets_path()` returns a path inside the Python package — which doesn't exist in the frozen app.

**Fix:** Patch `faster_whisper.utils.get_assets_path` at startup (see `transcriber.py` above).

**PyInstaller datas entry:**
```python
import faster_whisper
fw_path = os.path.dirname(faster_whisper.__file__)
datas = [
    (os.path.join(fw_path, 'assets'), 'faster_whisper/assets'),
]
```

---

## Phase 5: PyInstaller Spec

### `auto_subtitle.spec`

```python
# -*- mode: python ; coding: utf-8 -*-
import os
import sys
import faster_whisper

SPECPATH = os.path.dirname(os.path.abspath(SPEC))
PROJECT_ROOT = SPECPATH

# faster-whisper assets
fw_assets = os.path.join(os.path.dirname(faster_whisper.__file__), 'assets')

block_cipher = None

a = Analysis(
    [os.path.join(PROJECT_ROOT, 'auto_subtitle', 'main.py')],
    pathex=[PROJECT_ROOT],
    binaries=[
        (os.path.join(PROJECT_ROOT, 'assets', 'bin', 'ffmpeg'), 'bin'),
        (os.path.join(PROJECT_ROOT, 'assets', 'bin', 'ffprobe'), 'bin'),
    ],
    datas=[
        (os.path.join(PROJECT_ROOT, 'assets', 'fonts'), 'assets/fonts'),
        (fw_assets, 'faster_whisper/assets'),
    ],
    hiddenimports=[
        'faster_whisper',
        'faster_whisper.utils',
        'faster_whisper.audio',
        'faster_whisper.tokenizer',
        'faster_whisper.transcribe',
        'faster_whisper.vad',
        'ctranslate2',
        'onnxruntime',
        'huggingface_hub',
        'tokenizers',
        'av',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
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
    name='AutoSubtitle',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,          # NO console window
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch='arm64',
    codesign_identity=None,
    entitlements_file=None,
    icon=os.path.join(PROJECT_ROOT, 'assets', 'icons', 'app_icon.icns'),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='AutoSubtitle',
)

app = BUNDLE(
    coll,
    name='AutoSubtitle.app',
    icon=os.path.join(PROJECT_ROOT, 'assets', 'icons', 'app_icon.icns'),
    bundle_identifier='com.autosubtitle.app',
    version='1.0.0',
    info_plist={
        'NSHighResolutionCapable': True,
        'NSMicrophoneUsageDescription': 'Not required',
        'LSMinimumSystemVersion': '12.0',
        'CFBundleShortVersionString': '1.0.0',
        'CFBundleVersion': '1.0.0',
        'NSRequiresAquaSystemAppearance': False,
    },
)
```

---

## Phase 6: Build Commands

### Prerequisites

```bash
# Install Python dependencies
pip install \
    PySide6 \
    faster-whisper \
    pyinstaller \
    pyinstaller-hooks-contrib

# Download static ffmpeg (arm64, with libass)
# From: https://evermeet.cx/ffmpeg/
# Place at: assets/bin/ffmpeg
# Place at: assets/bin/ffprobe
chmod +x assets/bin/ffmpeg assets/bin/ffprobe

# Verify no Homebrew dylibs
otool -L assets/bin/ffmpeg | grep homebrew
# Must return NOTHING

# Verify libass support
assets/bin/ffmpeg -filters 2>&1 | grep ass
```

### Build App

```bash
cd /path/to/auto_subtitle_project
pyinstaller auto_subtitle.spec --clean --noconfirm
```

Output: `dist/AutoSubtitle.app`

### Verify App

```bash
# Check binary is arm64
file dist/AutoSubtitle.app/Contents/MacOS/AutoSubtitle
# → Mach-O 64-bit executable arm64

# Check ffmpeg is bundled
ls dist/AutoSubtitle.app/Contents/MacOS/bin/ffmpeg

# Check fonts are bundled
ls dist/AutoSubtitle.app/Contents/MacOS/assets/fonts/

# Check faster-whisper assets
ls dist/AutoSubtitle.app/Contents/MacOS/faster_whisper/assets/
```

---

## Phase 7: DMG Creation

### `build_dmg.sh`

```bash
#!/bin/bash
set -e

APP_NAME="AutoSubtitle"
APP_PATH="dist/${APP_NAME}.app"
DMG_NAME="${APP_NAME}-1.0.0-arm64.dmg"
VOLUME_NAME="${APP_NAME}"
DMG_STAGING="dist/dmg_staging"

# Ad-hoc codesign (no Apple Developer account required)
codesign --force --deep --sign - "${APP_PATH}"

# Create staging directory
rm -rf "${DMG_STAGING}"
mkdir -p "${DMG_STAGING}"
cp -R "${APP_PATH}" "${DMG_STAGING}/"
ln -s /Applications "${DMG_STAGING}/Applications"

# Create DMG
hdiutil create \
    -volname "${VOLUME_NAME}" \
    -srcfolder "${DMG_STAGING}" \
    -ov \
    -format UDZO \
    -imagekey zlib-level=9 \
    "dist/${DMG_NAME}"

echo "✅ DMG created: dist/${DMG_NAME}"
```

### Usage

```bash
chmod +x build_dmg.sh
./build_dmg.sh
```

---

## Phase 8: Expected .app Layout

```
dist/AutoSubtitle.app/
└── Contents/
    ├── Info.plist
    ├── MacOS/
    │   ├── AutoSubtitle              ← main executable
    │   ├── bin/
    │   │   ├── ffmpeg                ← static arm64 ffmpeg
    │   │   └── ffprobe               ← static arm64 ffprobe
    │   ├── assets/
    │   │   └── fonts/
    │   │       ├── NotoSans-Regular.ttf
    │   │       └── NotoSans-Bold.ttf
    │   ├── faster_whisper/
    │   │   └── assets/
    │   │       └── silero_vad_v6.onnx
    │   ├── PySide6/                  ← Qt frameworks
    │   ├── ctranslate2/              ← CTranslate2 libs
    │   └── *.so / *.dylib            ← Python extensions
    ├── Resources/
    │   └── app_icon.icns
    └── Frameworks/                   ← Qt frameworks (if BUNDLE mode)
```

---

## Phase 9: Verification Checklist

| Check | Method | Expected |
|-------|--------|----------|
| No Homebrew dylibs in ffmpeg | `otool -L assets/bin/ffmpeg` | Only `/usr/lib/*` |
| libass support in ffmpeg | `ffmpeg -filters \| grep ass` | `ass`, `subtitles` listed |
| arm64 binary | `file dist/AutoSubtitle.app/Contents/MacOS/AutoSubtitle` | `arm64` |
| No console window | `console=False` in spec | No terminal on launch |
| Fonts bundled | `ls .../assets/fonts/` | TTF files present |
| VAD model bundled | `ls .../faster_whisper/assets/` | `silero_vad_v6.onnx` present |
| ffmpeg executable | `ls -la .../bin/ffmpeg` | `-rwxr-xr-x` |
| Settings no crash | First launch on clean machine | No KeyError / AttributeError |
| Offline operation | Disconnect network, run app | Transcription works |
| Double-click launch | Open DMG, drag to Applications, double-click | App opens without terminal |

---

## Critical Engineering Notes

### 1. ffmpeg Filter Escaping

On macOS, the `ass` filter path must escape colons:
```python
ass_escaped = ass_abs.replace(":", "\\:")
```

### 2. faster-whisper Model Download

The Whisper model files (e.g., `base`) are downloaded to `~/.cache/huggingface/hub/` on first run. This is expected behavior — the model is NOT bundled in the app (too large). The app requires internet on first run per model, then works offline.

If fully offline is required from day 1, the model must be pre-downloaded and bundled — but this adds ~150MB per model to the app size.

### 3. PySide6 Qt Plugins

PyInstaller with PySide6 on macOS arm64 sometimes misses Qt plugins. If the app crashes on launch with Qt errors, add to spec:
```python
from PyInstaller.utils.hooks import collect_all
datas_pyside6, binaries_pyside6, hiddenimports_pyside6 = collect_all('PySide6')
```

### 4. ctranslate2 / onnxruntime

These packages have native extensions. PyInstaller should pick them up automatically, but if not, add explicit `collect_all` calls in the spec.

### 5. Ad-hoc Codesign

`codesign --force --deep --sign -` signs with an ad-hoc identity. This allows the app to run on the same machine and on other Macs with Gatekeeper disabled (`xattr -dr com.apple.quarantine AutoSubtitle.app`). For full distribution, an Apple Developer account is needed.

---

## Implementation Order for Code Mode

1. Create `auto_subtitle/path_utils.py`
2. Create `auto_subtitle/app_settings.py`
3. Create `auto_subtitle/transcriber.py`
4. Create `auto_subtitle/subtitle_writer.py`
5. Create `auto_subtitle/burner.py`
6. Create `auto_subtitle/ui/__init__.py`
7. Create `auto_subtitle/ui/main_window.py`
8. Create `auto_subtitle/ui/settings_dialog.py`
9. Create `auto_subtitle/main.py`
10. Create `auto_subtitle/__init__.py`
11. Create `auto_subtitle.spec`
12. Create `build_dmg.sh`
13. Create `requirements.txt`
14. Create placeholder `assets/` structure with README
