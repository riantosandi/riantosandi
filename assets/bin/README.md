# Static ffmpeg Binaries

Place the **fully static** macOS Apple Silicon (arm64) ffmpeg binaries here:

- `ffmpeg`   — main binary
- `ffprobe`  — probe binary

## CRITICAL REQUIREMENTS

The binaries MUST be:
- ✅ Statically compiled (NOT `--enable-shared`)
- ✅ arm64 architecture
- ✅ Include libass (for subtitle burn-in)
- ✅ Include libfreetype
- ✅ Include libfontconfig
- ✅ NO dependencies on `/opt/homebrew/lib/`
- ✅ NO dependencies on `/usr/local/lib/`

## Download Source

**https://evermeet.cx/ffmpeg/**

This site provides static macOS builds with all required codecs and filters.

Download:
- `ffmpeg` (static build, arm64)
- `ffprobe` (static build, arm64)

## Verification

After downloading, verify:

```bash
# Check architecture
file ffmpeg
# → ffmpeg: Mach-O 64-bit executable arm64

# Check no Homebrew dependencies
otool -L ffmpeg
# → Should only show:
#    /usr/lib/libSystem.B.dylib
#    /usr/lib/libiconv.2.dylib
# → Must NOT show /opt/homebrew/...

# Check libass support
./ffmpeg -filters 2>&1 | grep ass
# → Must show: ass, subtitles

# Make executable
chmod +x ffmpeg ffprobe
```

## Why Static?

Dynamic ffmpeg from Homebrew links against:
- `/opt/homebrew/lib/libass.dylib`
- `/opt/homebrew/lib/libfreetype.dylib`
- `/opt/homebrew/lib/libfontconfig.dylib`
- etc.

These libraries do NOT exist on a clean Mac without Homebrew.
The app would crash immediately on any machine without Homebrew installed.

A static binary has all these libraries compiled in — it works standalone.
