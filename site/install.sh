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
if [[ $(uname -s) == Darwin ]]; then
  NAMES="oncord-update-macos.zip oncord-macos.zip"
  NEED="curl ditto python3"   # the Mac release has the hook library prebuilt
else
  NAMES="oncord-update-linux.tar.gz oncord-linux.tar.gz"
  NEED="curl tar python3 make cc"
fi

fail() { echo "oncord: $1" >&2; exit 1; }

# fetch FILE: 1 if the release doesn't have it
fetch() {
  local code
  code=$(curl -sSL -w '%{http_code}' "$RELEASE/$1" -o "$WORK/$1") || fail "couldn't download $1"
  case $code in
    200) return 0 ;;
    404) rm -f "$WORK/$1"; return 1 ;;
    *) fail "GitHub answered with error $code" ;;
  esac
}

# checked FILE: is it the file the release was published with?
checked() {
  python3 - "$WORK/SHA256SUMS" "$WORK/$1" <<'EOF'
import hashlib, os, sys
sums, file = sys.argv[1:]
line = hashlib.sha256(open(file, "rb").read()).hexdigest() + "  " + os.path.basename(file)
sys.exit(line not in open(sums).read().splitlines())
EOF
}

# swap: exchanges $DEST and $NEW in one step where the system can
swap() {
  python3 - "$DEST" "$NEW" "$WORK/old" <<'EOF'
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

# leave_betas: switches "Get beta versions" off, or oncord would soon install a beta again
leave_betas() {
  python3 - "${XDG_CONFIG_HOME:-$HOME/.config}/oncord/settings.json" <<'EOF'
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
  # the same lock as core/updater.py: not while oncord is updating itself
  exec 9>"$DATA/update.lock"
  python3 -c 'import fcntl; fcntl.flock(9, fcntl.LOCK_EX)'
  rm -rf "$WORK"   # an install that was cut short
  mkdir "$WORK"
  trap 'rm -rf "$WORK"' EXIT

  echo "oncord: downloading the latest release"
  # new file name first; releases up to v0.1.4 only have the old one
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
    *.zip) ditto -x -k "$WORK/$file" "$WORK" ;;
    *) tar xzf "$WORK/$file" -C "$WORK" ;;
  esac
  [[ -f $NEW/VERSION && -f $NEW/install.sh ]] || fail "$file doesn't look like an oncord release"
  version=$(cat "$NEW/VERSION")
  if [[ -n $sums ]]; then   # releases up to v0.2.1 have none
    [[ $(printf '%s\n' "$version" 0.2.1 | sort -t. -k1,1n -k2,2n -k3,3n | tail -1) == 0.2.1 ]] ||
      fail "oncord v$version has no SHA256SUMS, so it can't be checked. Nothing was installed."
    echo "oncord: v$version has no SHA256SUMS, so the download wasn't checked"
  fi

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
