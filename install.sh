#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# oncord installer for Linux. It never touches Discord's own files or your system trust store.
#   ./install.sh --no-inject   keep the normal Discord entry as it is (otherwise it opens Discord
#                              with oncord; undo any time with `oncord uninject`)
#   ./install.sh --update      (the auto-updater) keep the entry as it is now
#   ./install.sh --prepare DIR (updates) only set up and build this copy, which then replaces DIR
#   ./install.sh --prepared    (updates) --prepare was run, do the rest
set -euo pipefail
ROOT=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
cd "$ROOT"

if [[ $(uname -s) == Darwin ]]; then exec bash "$ROOT/macos/install.sh" "$@"; fi

. launchers/environment.sh
install_options "$@"

if [[ $PREPARED == 0 ]]; then
  echo "oncord: setting up Python"
  if ! own_python; then
    if ! command -v python3 >/dev/null; then
      if [[ -d python ]]; then echo "oncord: the Python that oncord brings doesn't work on this PC" >&2; fi
      echo "oncord: install Python 3.14+ first" >&2
      exit 1
    fi
    rm -rf python
    setup_environment python3 "$PREPARE"
  fi
  if [[ -f preload/Makefile ]]; then   # otherwise the library is there, without its sources
    command -v cc >/dev/null || { echo "oncord: install a C compiler (gcc or clang) first" >&2; exit 1; }
    command -v make >/dev/null || { echo "oncord: install make first" >&2; exit 1; }
    echo "oncord: building the preload library"
    make -s -C preload
  fi
fi
if [[ -n $PREPARE ]]; then exit 0; fi
PYTHON=python3
if [[ -x python/bin/python ]]; then PYTHON=$ROOT/python/bin/python; fi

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
Icon=$ROOT/assets/icon-256.png
Terminal=false
Categories=Network;InstantMessaging;
StartupWMClass=discord
EOF
# A reinstall or update keeps what you chose; only a first install run by a person (output to a
# terminal) turns it on by itself.
STATE=${XDG_DATA_HOME:-$HOME/.local/share}/oncord
if [[ " $* " == *" --no-inject "* ]]; then
  if [[ -e "$STATE/launcher.json" ]]; then "$PYTHON" -s core/launcher.py uninject; fi
elif [[ -e "$STATE/launcher.json" ]] ||
     [[ ! -e "$STATE/launcher-chosen" && " $* " != *" --update "* && -t 1 ]]; then
  "$PYTHON" -s core/launcher.py inject
fi
if [[ -t 1 || " $* " == *" --no-inject "* ]]; then mkdir -p "$STATE" && touch "$STATE/launcher-chosen"; fi
echo "oncord: installed. Open 'Discord' or 'oncord' from your app launcher, or run 'oncord'."
echo "oncord: to open the normal Discord again: 'oncord uninject' (turn it back on: 'oncord inject')."
case ":$PATH:" in *":$BIN:"*) ;; *) echo "oncord: add $BIN to your PATH to run it by name";; esac
