# Bundled Fonts

Place TTF or OTF font files in this directory.

These fonts will be:
1. Bundled inside the .app by PyInstaller
2. Resolved at runtime via `path_utils.get_fonts_dir()`
3. Passed to ffmpeg's `ass` filter via `fontsdir=` parameter

## Recommended Fonts

Download NotoSans (supports many languages):
- https://fonts.google.com/noto/specimen/Noto+Sans

Required files:
- `NotoSans-Regular.ttf`
- `NotoSans-Bold.ttf`

## Download Script

```bash
curl -fsSL -o NotoSans-Regular.ttf \
    "https://github.com/notofonts/noto-fonts/raw/main/hinted/ttf/NotoSans/NotoSans-Regular.ttf"

curl -fsSL -o NotoSans-Bold.ttf \
    "https://github.com/notofonts/noto-fonts/raw/main/hinted/ttf/NotoSans/NotoSans-Bold.ttf"
```

## Notes

- Font names in the ASS file must match the filename (without extension)
- The `fontsdir=` parameter in ffmpeg tells libass where to find the fonts
- All fonts in this directory are available in the Settings dialog
