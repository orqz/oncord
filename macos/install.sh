#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# oncord installer for macOS (../install.sh runs this on a Mac). It never touches Discord's own app
# or your keychain's trust settings.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
. launchers/environment.sh
install_options "$@"

# macOS won't load a library that is "quarantined" (from a browser download) into Phoenix. These are
# oncord's own files only.
xattr -dr com.apple.quarantine "$ROOT" 2>/dev/null || true

if [ "$PREPARED" = 0 ]; then
    PY=""
    for p in python3.14 python3.13 python3.12 python3; do
        if command -v "$p" >/dev/null && "$p" -c 'import sys; sys.exit(sys.version_info < (3, 12))' 2>/dev/null; then
            PY=$p; break
        fi
    done
    [ -n "$PY" ] || { echo "oncord: install Python 3.12 or newer first (python.org or 'brew install python')" >&2; exit 1; }

    echo "oncord: setting up the Python environment"
    setup_environment "$PY" "$PREPARE"

    if [ ! -f macos/oncord_mac.dylib ]; then
        echo "oncord: building the hook library"
        command -v cc >/dev/null || { echo "oncord: install Xcode's command line tools first: xcode-select --install" >&2; exit 1; }
        make -s -C macos
    fi
    chmod +x macos/oncord
fi
if [ -n "$PREPARE" ]; then exit 0; fi

BIN=$HOME/.local/bin
mkdir -p "$BIN"
ln -sf "$ROOT/macos/oncord" "$BIN/oncord"

# ~/Applications/oncord.app, for Launchpad and Spotlight: its program is a script that runs the
# launcher.
APP=$HOME/Applications/oncord.app
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cat > "$APP/Contents/MacOS/oncord" <<EOF
#!/bin/bash
exec "$ROOT/macos/oncord" >>"\$HOME/.local/share/oncord/launcher.log" 2>&1
EOF
chmod +x "$APP/Contents/MacOS/oncord"
cat > "$APP/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key><string>oncord</string>
    <key>CFBundleDisplayName</key><string>oncord</string>
    <key>CFBundleIdentifier</key><string>dev.oncord.launcher</string>
    <key>CFBundleExecutable</key><string>oncord</string>
    <key>CFBundleIconFile</key><string>oncord</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleVersion</key><string>$(cat VERSION)</string>
    <key>CFBundleShortVersionString</key><string>$(cat VERSION)</string>
    <key>LSUIElement</key><true/>
</dict>
</plist>
EOF
# icon: the logo, as an .icns
ICONSET=$(mktemp -d)/oncord.iconset
mkdir -p "$ICONSET"
for s in 16 32 128 256; do
    sips -z $s $s assets/icon-256.png --out "$ICONSET/icon_${s}x${s}.png" >/dev/null 2>&1 || true
done
iconutil -c icns "$ICONSET" -o "$APP/Contents/Resources/oncord.icns" 2>/dev/null || true
rm -rf "$(dirname "$ICONSET")"
mkdir -p "$HOME/.local/share/oncord"

echo "oncord: installed. Open 'oncord' from Launchpad or Spotlight, or run 'oncord'."
echo "        The first start prepares oncord's copy of Phoenix; sign in to Discord there once."
case ":$PATH:" in *":$BIN:"*) ;; *) echo "oncord: add $BIN to your PATH to run it by name";; esac
