#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# One-line oncord install for Linux and macOS:
#
#   curl -fsSL https://oncord.dev/install.sh | bash
#
# Downloads the latest release, checks it against SHA256SUMS, sets it up beside ~/.local/share/oncord/app and swaps the
# two. Run it again to update, or to go back from a beta. Nothing outside your home folder changes.
set -euo pipefail
DATA=${XDG_DATA_HOME:-$HOME/.local/share}/oncord
DEST=$DATA/app
WORK=$DEST.oncord-update   # the same folder as core/updater.py's
NEW=$WORK/oncord
RELEASE=https://github.com/orqz/oncord/releases/latest/download
CPU=$(uname -m)
if [[ $CPU == aarch64 ]]; then CPU=arm64; fi
if [[ $(uname -s) == Darwin ]]; then
  # Intel's bash on an Apple Silicon Mac is told it's on Intel
  if [[ $(sysctl -n hw.optional.arm64 2>/dev/null) == 1 ]]; then CPU=arm64; fi
  NAMES="oncord-update-macos-$CPU.zip oncord-update-macos.zip oncord-macos.zip"
  NEED="curl ditto shasum"
else
  NAMES="oncord-update-linux-$CPU.tar.gz oncord-update-linux.tar.gz oncord-linux.tar.gz"
  NEED="curl tar sha256sum"
fi
OWN_PYTHON=0

fail() { echo "oncord: $1" >&2; exit 1; }

# 1 if the release doesn't have it
fetch() {
  local code
  code=$(curl -sSL -w '%{http_code}' "$RELEASE/$1" -o "$GOT/$1") || fail "couldn't download $1"
  case $code in
    200) return 0 ;;
    404) rm -f "$GOT/$1"; return 1 ;;
    *) fail "GitHub answered with error $code" ;;
  esac
}

# with the release's own, wherever it is now (swap moves it)
run_python() {
  local folder
  if [[ $OWN_PYTHON == 1 ]]; then
    for folder in "$NEW" "$DEST"; do
      if [[ -x $folder/python/bin/python ]]; then "$folder/python/bin/python" -s "$@"; return; fi
    done
  fi
  python3 "$@"
}

# Is it the file the release was published with?
checked() {
  local sum
  if command -v sha256sum >/dev/null; then sum=$(sha256sum <"$GOT/$1"); else sum=$(shasum -a 256 <"$GOT/$1"); fi
  grep -qxF "${sum%% *}  $1" "$GOT/SHA256SUMS"
}

# In one step where the system can.
swap() {
  run_python - "$DEST" "$NEW" "$WORK/old" <<'EOF'
import ctypes, os, sys
dest, new, spare = sys.argv[1:]
a, b, libc = os.fsencode(dest), os.fsencode(new), ctypes.CDLL(None)
try:
    if sys.platform == "darwin":
        failed = libc.renamex_np(a, b, 2)
    else:
        failed = libc.renameat2(-100, a, -100, b, 2)
except AttributeError:
    failed = True
if failed:
    os.rename(dest, spare)
    try:
        os.rename(new, dest)
    except OSError:
        os.rename(spare, dest)
        raise
    os.rename(spare, new)
EOF
}

# or oncord would soon install a beta again
leave_betas() {
  run_python - "${XDG_CONFIG_HOME:-$HOME/.config}/oncord/settings.json" <<'EOF'
import json, os, sys, tempfile
file = sys.argv[1]
try:
    data = json.loads(open(file, "rb").read())
    if data.get("test_versions"):
        data["test_versions"] = False
        fd, new = tempfile.mkstemp(dir=os.path.dirname(file))
        with open(fd, "w", encoding="utf-8") as f:
            f.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        os.replace(new, file)
        print("oncord: switched beta versions off")
except FileNotFoundError:
    pass
except (OSError, ValueError, AttributeError) as e:
    print(f"oncord: couldn't switch beta versions off: {e}", file=sys.stderr)
EOF
}

main() {
  local c name version sums="" file="" prepared=""
  for c in $NEED; do
    command -v "$c" >/dev/null || fail "please install '$c' first"
  done

  mkdir -p "$DATA"
  # a folder of its own: only the Python in the download can wait for the lock
  rm -rf "$DATA"/download.*
  GOT=$(mktemp -d "$DATA/download.XXXXXX")
  trap 'rm -rf "$GOT"' EXIT

  echo "oncord: downloading the latest release"
  # releases up to v0.1.4 only have the old name
  for name in $NAMES; do
    if fetch "$name"; then file=$name; break; fi
  done
  [[ -n $file ]] || fail "the latest release has no file for this system"
  if fetch SHA256SUMS; then
    checked "$file" || fail "$file doesn't match the release's SHA256SUMS: damaged or changed. Nothing was installed. Try again later."
  else
    sums=missing
  fi
  case $file in
    *.zip) ditto -x -k "$GOT/$file" "$GOT" ;;
    *) tar xzf "$GOT/$file" --no-same-owner -C "$GOT" ;;
  esac
  [[ -f $GOT/oncord/VERSION && -f $GOT/oncord/install.sh ]] || fail "$file doesn't look like an oncord release"
  version=$(cat "$GOT/oncord/VERSION")
  if [[ -n $sums ]]; then   # releases up to v0.2.1 have none
    [[ $(printf '%s\n' "$version" 0.2.1 | sort -t. -k1,1n -k2,2n -k3,3n | tail -1) == 0.2.1 ]] ||
      fail "oncord v$version has no SHA256SUMS, so it can't be checked. Nothing was installed."
    echo "oncord: v$version has no SHA256SUMS, so the download wasn't checked"
  fi

  if "$GOT/oncord/python/bin/python" -c '' 2>/dev/null; then OWN_PYTHON=1
  elif ! command -v python3 >/dev/null; then fail "please install 'python3' first"; fi

  # the same lock as core/updater.py: not while oncord is updating itself
  exec 9>"$DATA/update.lock"
  local lock='import fcntl; fcntl.flock(9, fcntl.LOCK_EX)'
  if [[ $OWN_PYTHON == 1 ]]; then "$GOT/oncord/python/bin/python" -s -c "$lock"; else python3 -c "$lock"; fi
  rm -rf "$WORK"   # an install that was cut short
  trap 'rm -rf "$GOT" "$WORK"' EXIT
  mkdir "$WORK"
  mv "$GOT/oncord" "$NEW"

  # releases up to v0.2.1 can only be set up in their final place
  if grep -q -- '--prepare)' "$NEW/launchers/environment.sh" 2>/dev/null; then
    bash "$NEW/install.sh" --prepare "$DEST"
    prepared=--prepared
  fi
  leave_betas
  sync   # a power cut must not leave the new names with empty files
  if [[ -d $DEST ]]; then
    swap
    if ! bash "$DEST/install.sh" $prepared "$@"; then   # e.g. --no-inject
      swap
      fail "setting up the new version failed, so the one you had is back"
    fi
  else
    mv "$NEW" "$DEST"
    bash "$DEST/install.sh" $prepared "$@"
  fi
  # what the installer app leaves when it is cut short: it would put that old copy back
  rm -rf "$DEST.old" "$DEST.new" "$DEST.done"
}

main "$@"
