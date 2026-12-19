#!/usr/bin/env bash
set -euo pipefail
DEST=${XDG_DATA_HOME:-$HOME/.local/share}/oncord/app
if [[ $(uname -s) == Darwin ]]; then
  URL=https://github.com/orqz/oncord/releases/latest/download/oncord-macos.zip
  NEED="curl ditto python3"   # the Mac release has the hook library prebuilt
else
  URL=https://github.com/orqz/oncord/releases/latest/download/oncord-linux.tar.gz
  NEED="curl tar python3 make cc"
fi

for c in $NEED; do
  command -v "$c" >/dev/null || { echo "oncord: please install '$c' first" >&2; exit 1; }
done

tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
echo "oncord: downloading the latest release"
if [[ $URL == *.zip ]]; then
  curl -fsSL "$URL" -o "$tmp/oncord.zip"
  ditto -x -k "$tmp/oncord.zip" "$tmp"
else
  curl -fsSL "$URL" -o "$tmp/oncord.tar.gz"
  tar xzf "$tmp/oncord.tar.gz" -C "$tmp"
fi

mkdir -p "$DEST"
find "$DEST" -mindepth 1 -maxdepth 1 ! -name .venv -exec rm -rf {} +
cp -r "$tmp/oncord/." "$DEST/"
bash "$DEST/install.sh" "$@"   # e.g. --no-inject
