#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
ROOT=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
cd "$ROOT"

if [[ $(uname -s) == Darwin ]]; then exec bash "$ROOT/macos/install.sh" "$@"; fi

command -v python3 >/dev/null || { echo "oncord: install Python 3.14+ first" >&2; exit 1; }
command -v cc >/dev/null || { echo "oncord: install a C compiler (gcc or clang) first" >&2; exit 1; }
command -v make >/dev/null || { echo "oncord: install make first" >&2; exit 1; }

echo "oncord: setting up the Python environment"
python3 -m venv .venv
./.venv/bin/pip install -q --upgrade pip
./.venv/bin/pip install -q -r requirements.txt

echo "oncord: building the preload library"
make -s -C preload

BIN=${XDG_BIN_HOME:-$HOME/.local/bin}
mkdir -p "$BIN"
ln -sf "$ROOT/oncord" "$BIN/oncord"
APPS=${XDG_DATA_HOME:-$HOME/.local/share}/applications
mkdir -p "$APPS"
cat > "$APPS/oncord.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=oncord
GenericName=Discord with oncord
Comment=Discord Phoenix with oncord's plugins
Exec=$ROOT/oncord
Icon=$ROOT/assets/plug-256.png
Terminal=false
Categories=Network;InstantMessaging;
StartupWMClass=discord
EOF
STATE=${XDG_DATA_HOME:-$HOME/.local/share}/oncord
if [[ " $* " == *" --no-inject "* ]]; then
  if [[ -e "$STATE/launcher.json" ]]; then python3 core/launcher.py uninject; fi
elif [[ -e "$STATE/launcher.json" ]] ||
     [[ ! -e "$STATE/launcher-chosen" && " $* " != *" --update "* && -t 1 ]]; then
  python3 core/launcher.py inject
fi
if [[ -t 1 || " $* " == *" --no-inject "* ]]; then mkdir -p "$STATE" && touch "$STATE/launcher-chosen"; fi
echo "oncord: installed. Open 'Discord' or 'oncord' from your app launcher, or run 'oncord'."
echo "oncord: to open the normal Discord again: 'oncord uninject' (turn it back on: 'oncord inject')."
case ":$PATH:" in *":$BIN:"*) ;; *) echo "oncord: add $BIN to your PATH to run it by name";; esac
