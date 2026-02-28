# App Icon

Place the macOS app icon here:

- `app_icon.icns` — macOS icon bundle (required for .app and DMG)

## Creating an .icns File

### Option 1: Using iconutil (macOS built-in)

```bash
# Create iconset directory
mkdir app_icon.iconset

# Place PNG files at required sizes:
# icon_16x16.png
# icon_16x16@2x.png  (32x32)
# icon_32x32.png
# icon_32x32@2x.png  (64x64)
# icon_128x128.png
# icon_128x128@2x.png (256x256)
# icon_256x256.png
# icon_256x256@2x.png (512x512)
# icon_512x512.png
# icon_512x512@2x.png (1024x1024)

# Convert to .icns
iconutil -c icns app_icon.iconset -o app_icon.icns
```

### Option 2: Using sips to resize a single PNG

```bash
# Start with a 1024x1024 PNG
mkdir app_icon.iconset
for size in 16 32 64 128 256 512 1024; do
    sips -z $size $size source_1024.png --out app_icon.iconset/icon_${size}x${size}.png
done
iconutil -c icns app_icon.iconset -o app_icon.icns
rm -rf app_icon.iconset
```

### Option 3: Online converter

Use https://cloudconvert.com/png-to-icns with a 1024x1024 PNG.

## Notes

- If `app_icon.icns` is missing, PyInstaller will use a default icon
- The build script will attempt to create a placeholder icon automatically
- For production release, use a proper designed icon
