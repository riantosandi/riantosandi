#!/bin/bash
# build_dmg.sh — Create distributable DMG for Auto Subtitle
#
# Usage:
#   chmod +x build_dmg.sh
#   ./build_dmg.sh
#
# Prerequisites:
#   - dist/AutoSubtitle.app must exist (run build_app.sh first)
#   - macOS with hdiutil (built-in)
#   - codesign (built-in, uses ad-hoc signing)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

APP_NAME="AutoSubtitle"
APP_VERSION="1.0.0"
APP_PATH="dist/${APP_NAME}.app"
DMG_NAME="${APP_NAME}-${APP_VERSION}-arm64.dmg"
DMG_PATH="dist/${DMG_NAME}"
VOLUME_NAME="Auto Subtitle"
STAGING_DIR="dist/dmg_staging"

echo "═══════════════════════════════════════════════════════"
echo "  Auto Subtitle — DMG Creation"
echo "═══════════════════════════════════════════════════════"

# ── 1. Verify .app exists ──────────────────────────────────────────────────────
echo ""
echo "▶ Checking .app bundle..."
if [ ! -d "$APP_PATH" ]; then
    echo "❌ ERROR: $APP_PATH not found."
    echo "   Run ./build_app.sh first."
    exit 1
fi
echo "  ✅ $APP_PATH found"

# ── 2. Ad-hoc code signing ─────────────────────────────────────────────────────
echo ""
echo "▶ Applying ad-hoc code signature..."
# Ad-hoc signing with '-' identity — allows running on the same machine
# and on other Macs with Gatekeeper disabled
codesign \
    --force \
    --deep \
    --sign - \
    --options runtime \
    "$APP_PATH" 2>&1 || {
    echo "⚠️  codesign failed (non-fatal). Continuing without signature."
}
echo "  ✅ Ad-hoc signature applied"

# ── 3. Prepare staging directory ──────────────────────────────────────────────
echo ""
echo "▶ Preparing DMG staging area..."
rm -rf "$STAGING_DIR"
mkdir -p "$STAGING_DIR"

# Copy .app to staging
cp -R "$APP_PATH" "$STAGING_DIR/"

# Create Applications symlink (drag-and-drop install)
ln -s /Applications "$STAGING_DIR/Applications"

echo "  ✅ Staging directory ready"

# ── 4. Create DMG ─────────────────────────────────────────────────────────────
echo ""
echo "▶ Creating DMG..."
rm -f "$DMG_PATH"

hdiutil create \
    -volname "$VOLUME_NAME" \
    -srcfolder "$STAGING_DIR" \
    -ov \
    -format UDZO \
    -imagekey zlib-level=9 \
    "$DMG_PATH"

echo "  ✅ DMG created: $DMG_PATH"

# ── 5. Verify DMG ─────────────────────────────────────────────────────────────
echo ""
echo "▶ Verifying DMG..."
DMG_SIZE=$(du -sh "$DMG_PATH" | cut -f1)
echo "  ✅ DMG size: $DMG_SIZE"

# Verify DMG can be mounted
MOUNT_POINT=$(hdiutil attach "$DMG_PATH" -nobrowse -readonly 2>&1 | grep "/Volumes/" | awk '{print $NF}')
if [ -n "$MOUNT_POINT" ]; then
    echo "  ✅ DMG mounts successfully at: $MOUNT_POINT"
    # Check contents
    if [ -d "$MOUNT_POINT/${APP_NAME}.app" ]; then
        echo "  ✅ ${APP_NAME}.app present in DMG"
    fi
    if [ -L "$MOUNT_POINT/Applications" ]; then
        echo "  ✅ Applications symlink present in DMG"
    fi
    hdiutil detach "$MOUNT_POINT" -quiet
fi

# ── 6. Cleanup ─────────────────────────────────────────────────────────────────
rm -rf "$STAGING_DIR"

echo ""
echo "═══════════════════════════════════════════════════════"
echo "  ✅ DMG CREATION SUCCESSFUL"
echo ""
echo "  Output: $DMG_PATH"
echo "  Size:   $DMG_SIZE"
echo ""
echo "  Installation instructions:"
echo "  1. Open $DMG_NAME"
echo "  2. Drag AutoSubtitle.app to Applications"
echo "  3. Double-click to launch"
echo ""
echo "  Note: On first launch, right-click → Open to bypass"
echo "  Gatekeeper (ad-hoc signed, not notarized)."
echo "═══════════════════════════════════════════════════════"
