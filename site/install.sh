#!/usr/bin/env bash
set -euo pipefail
URL=https://github.com/orqz/oncord/releases/latest/download/oncord-linux.tar.gz
DEST=${XDG_DATA_HOME:-$HOME/.local/share}/oncord/app

for c in curl tar python3 make cc; do
  command -v "$c" >/dev/null || { echo "oncord: please install '$c' first" >&2; exit 1; }
done

tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
echo "oncord: downloading the latest release"
curl -fsSL "$URL" -o "$tmp/oncord.tar.gz"
tar xzf "$tmp/oncord.tar.gz" -C "$tmp"

mkdir -p "$DEST"
find "$DEST" -mindepth 1 -maxdepth 1 ! -name .venv -exec rm -rf {} +
cp -r "$tmp/oncord/." "$DEST/"
bash "$DEST/install.sh"
