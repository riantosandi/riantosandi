#!/bin/bash
# build_app.sh — Build Auto Subtitle.app for macOS Apple Silicon
#
# Usage:
#   chmod +x build_app.sh
#   ./build_app.sh
#
# Prerequisites:
#   - Python 3.10+ (arm64) with pip
#   - assets/bin/ffmpeg  (static arm64 with libass)
#   - assets/bin/ffprobe (static arm64)
#   - assets/fonts/      (TTF/OTF fonts)
#   - assets/icons/app_icon.icns

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "═══════════════════════════════════════════════════════"
echo "  Auto Subtitle — macOS Apple Silicon Build"
echo "═══════════════════════════════════════════════════════"

# ── 1. Verify Python architecture ─────────────────────────────────────────────
echo ""
echo "▶ Checking Python architecture..."
PYTHON_ARCH=$(python3 -c "import platform; print(platform.machine())")
if [ "$PYTHON_ARCH" != "arm64" ]; then
    echo "❌ ERROR: Python is $PYTHON_ARCH, but arm64 is required."
    echo "   Install Python 3.10+ for Apple Silicon from python.org"
    exit 1
fi
echo "  ✅ Python: $PYTHON_ARCH"

# ── 2. Verify static ffmpeg ────────────────────────────────────────────────────
echo ""
echo "▶ Checking static ffmpeg..."
FFMPEG="assets/bin/ffmpeg"
FFPROBE="assets/bin/ffprobe"

if [ ! -f "$FFMPEG" ]; then
    echo "❌ ERROR: $FFMPEG not found."
    echo ""
    echo "   Download static arm64 ffmpeg from:"
    echo "   https://evermeet.cx/ffmpeg/"
    echo ""
    echo "   Then place the binary at: assets/bin/ffmpeg"
    echo "   And run: chmod +x assets/bin/ffmpeg"
    exit 1
fi

if [ ! -f "$FFPROBE" ]; then
    echo "❌ ERROR: $FFPROBE not found."
    echo "   Download from: https://evermeet.cx/ffmpeg/"
    exit 1
fi

# Ensure executability
chmod +x "$FFMPEG" "$FFPROBE"

# Verify arm64
FFMPEG_ARCH=$(file "$FFMPEG" | grep -o "arm64\|x86_64" | head -1)
if [ "$FFMPEG_ARCH" != "arm64" ]; then
    echo "❌ ERROR: ffmpeg binary is $FFMPEG_ARCH, but arm64 is required."
    exit 1
fi
echo "  ✅ ffmpeg: arm64 static binary found"

# Verify no Homebrew dylibs
HOMEBREW_DEPS=$(otool -L "$FFMPEG" 2>/dev/null | grep -i homebrew || true)
if [ -n "$HOMEBREW_DEPS" ]; then
    echo "❌ ERROR: ffmpeg has Homebrew dependencies:"
    echo "$HOMEBREW_DEPS"
    echo "   You must use a FULLY STATIC ffmpeg binary."
    exit 1
fi
echo "  ✅ ffmpeg: no Homebrew dependencies"

# Verify libass support
ASS_SUPPORT=$("$FFMPEG" -filters 2>&1 | grep -c "ass" || true)
if [ "$ASS_SUPPORT" -eq 0 ]; then
    echo "❌ ERROR: ffmpeg does not support the 'ass' filter."
    echo "   Download a static build that includes libass."
    exit 1
fi
echo "  ✅ ffmpeg: libass filter supported"

# ── 3. Verify fonts ────────────────────────────────────────────────────────────
echo ""
echo "▶ Checking fonts..."
FONTS_DIR="assets/fonts"
if [ ! -d "$FONTS_DIR" ] || [ -z "$(ls -A "$FONTS_DIR" 2>/dev/null)" ]; then
    echo "⚠️  WARNING: No fonts found in $FONTS_DIR"
    echo "   Creating directory and downloading NotoSans..."
    mkdir -p "$FONTS_DIR"
    # Download NotoSans if curl is available
    if command -v curl &>/dev/null; then
        curl -fsSL -o "$FONTS_DIR/NotoSans-Regular.ttf" \
            "https://github.com/notofonts/noto-fonts/raw/main/hinted/ttf/NotoSans/NotoSans-Regular.ttf" || true
        curl -fsSL -o "$FONTS_DIR/NotoSans-Bold.ttf" \
            "https://github.com/notofonts/noto-fonts/raw/main/hinted/ttf/NotoSans/NotoSans-Bold.ttf" || true
    fi
fi
FONT_COUNT=$(ls "$FONTS_DIR"/*.ttf "$FONTS_DIR"/*.otf 2>/dev/null | wc -l | tr -d ' ')
echo "  ✅ Fonts: $FONT_COUNT font file(s) found"

# ── 4. Verify app icon ─────────────────────────────────────────────────────────
echo ""
echo "▶ Checking app icon..."
ICON="assets/icons/app_icon.icns"
if [ ! -f "$ICON" ]; then
    echo "⚠️  WARNING: App icon not found at $ICON"
    echo "   Creating a placeholder icon..."
    mkdir -p "assets/icons"
    # Create a minimal placeholder .icns using sips if available
    if command -v sips &>/dev/null && command -v iconutil &>/dev/null; then
        ICONSET_DIR="assets/icons/app_icon.iconset"
        mkdir -p "$ICONSET_DIR"
        # Create a simple 1024x1024 PNG placeholder
        python3 -c "
from PIL import Image, ImageDraw, ImageFont
import os
img = Image.new('RGBA', (1024, 1024), (30, 30, 46, 255))
draw = ImageDraw.Draw(img)
draw.ellipse([100, 100, 924, 924], fill=(137, 180, 250, 255))
draw.text((512, 512), 'AS', fill=(30, 30, 46, 255), anchor='mm')
img.save('assets/icons/icon_1024.png')
" 2>/dev/null || true
        if [ -f "assets/icons/icon_1024.png" ]; then
            for size in 16 32 64 128 256 512 1024; do
                sips -z $size $size "assets/icons/icon_1024.png" \
                    --out "$ICONSET_DIR/icon_${size}x${size}.png" &>/dev/null || true
            done
            iconutil -c icns "$ICONSET_DIR" -o "$ICON" 2>/dev/null || true
            rm -rf "$ICONSET_DIR" "assets/icons/icon_1024.png"
        fi
    fi
    if [ ! -f "$ICON" ]; then
        echo "   Could not create icon. Build will continue without icon."
    fi
else
    echo "  ✅ App icon found"
fi

# ── 5. Install Python dependencies ────────────────────────────────────────────
echo ""
echo "▶ Installing Python dependencies..."
pip install --quiet --upgrade \
    PySide6 \
    faster-whisper \
    pyinstaller \
    pyinstaller-hooks-contrib
echo "  ✅ Dependencies installed"

# ── 6. Clean previous build ────────────────────────────────────────────────────
echo ""
echo "▶ Cleaning previous build artifacts..."
rm -rf build/ dist/
echo "  ✅ Clean"

# ── 7. Run PyInstaller ─────────────────────────────────────────────────────────
echo ""
echo "▶ Running PyInstaller..."
pyinstaller auto_subtitle.spec --clean --noconfirm

# ── 8. Verify output ───────────────────────────────────────────────────────────
echo ""
echo "▶ Verifying build output..."
APP="dist/AutoSubtitle.app"

if [ ! -d "$APP" ]; then
    echo "❌ ERROR: $APP was not created."
    exit 1
fi

# Check main executable
MAIN_EXE="$APP/Contents/MacOS/AutoSubtitle"
if [ ! -f "$MAIN_EXE" ]; then
    echo "❌ ERROR: Main executable not found: $MAIN_EXE"
    exit 1
fi

EXE_ARCH=$(file "$MAIN_EXE" | grep -o "arm64\|x86_64" | head -1)
echo "  ✅ Main executable: $EXE_ARCH"

# Check bundled ffmpeg
BUNDLED_FFMPEG="$APP/Contents/MacOS/bin/ffmpeg"
if [ ! -f "$BUNDLED_FFMPEG" ]; then
    echo "❌ ERROR: Bundled ffmpeg not found: $BUNDLED_FFMPEG"
    exit 1
fi
echo "  ✅ Bundled ffmpeg present"

# Check fonts
BUNDLED_FONTS="$APP/Contents/MacOS/assets/fonts"
if [ ! -d "$BUNDLED_FONTS" ]; then
    echo "⚠️  WARNING: Bundled fonts directory not found: $BUNDLED_FONTS"
else
    echo "  ✅ Bundled fonts present"
fi

# Check faster-whisper assets
FW_ASSETS="$APP/Contents/MacOS/faster_whisper/assets"
if [ ! -d "$FW_ASSETS" ]; then
    echo "⚠️  WARNING: faster-whisper assets not found: $FW_ASSETS"
else
    echo "  ✅ faster-whisper assets present"
fi

echo ""
echo "═══════════════════════════════════════════════════════"
echo "  ✅ BUILD SUCCESSFUL"
echo "  Output: $APP"
echo "═══════════════════════════════════════════════════════"
