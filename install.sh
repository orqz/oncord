#!/usr/bin/env bash
set -euo pipefail
ROOT=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
cd "$ROOT"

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
echo "oncord: installed. Run 'oncord' to start Discord with oncord."
case ":$PATH:" in *":$BIN:"*) ;; *) echo "oncord: add $BIN to your PATH to run it by name";; esac
