#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
DEST=${XDG_DATA_HOME:-$HOME/.local/share}/oncord/app
if [[ $(uname -s) == Darwin ]]; then
  NAMES="oncord-update-macos.zip oncord-macos.zip"
  NEED="curl ditto python3"   # the Mac release has the hook library prebuilt
else
  NAMES="oncord-update-linux.tar.gz oncord-linux.tar.gz"
  NEED="curl tar python3 make cc"
fi

for c in $NEED; do
  command -v "$c" >/dev/null || { echo "oncord: please install '$c' first" >&2; exit 1; }
done

tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
echo "oncord: downloading the latest release"
# new file name first; releases up to v0.1.4 only have the old one
for name in $NAMES; do
  curl -fsSL "https://github.com/orqz/oncord/releases/latest/download/$name" -o "$tmp/$name" && break
done
if [[ -f $tmp/oncord-update-macos.zip || -f $tmp/oncord-macos.zip ]]; then
  ditto -x -k "$tmp"/*.zip "$tmp"
else
  tar xzf "$tmp"/*.tar.gz -C "$tmp"
fi

mkdir -p "$DEST"
find "$DEST" -mindepth 1 -maxdepth 1 ! -name .venv -exec rm -rf {} +
cp -r "$tmp/oncord/." "$DEST/"
bash "$DEST/install.sh" "$@"   # e.g. --no-inject
