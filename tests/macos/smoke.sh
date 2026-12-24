#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# macOS checks for CI, run from the repo root. Needs macos/oncord_mac.dylib and .venv (bash
# install.sh).
#
#   tests/macos/smoke.sh           the hook library, with a small test program
#   tests/macos/smoke.sh phoenix   also the real Mac Phoenix through macos/oncord: its traffic and a
#                                  switch in oncord's settings must reach the proxy
set -euo pipefail
ROOT=$(pwd)
DATA=$HOME/.local/share/oncord
PORT=${ONCORD_PORT:-47443}
DYLIB=$ROOT/macos/oncord_mac.dylib
CA=$DATA/mitmproxy/mitmproxy-ca-cert.pem
mkdir -p "$DATA"

echo "== the library"
file "$DYLIB"
otool -l "$DYLIB" | grep -q __interpose || { echo "FAIL: no __interpose section"; exit 1; }

cc -O1 -Wall -o /tmp/oncord-smoke tests/macos/smoke.c -framework CoreFoundation -framework Security

echo "== proxy"
.venv/bin/mitmdump -q --listen-host 127.0.0.1 --set confdir="$DATA/mitmproxy" \
    --mode "reverse:https://discord.com@$PORT" --set keep_host_header=true \
    -s core/oncord.py >"$DATA/proxy.log" 2>&1 &
MITM=$!
trap 'kill $MITM 2>/dev/null || true' EXIT
for _ in $(seq 100); do [ -f "$CA" ] && (exec 3<>"/dev/tcp/127.0.0.1/$PORT") 2>/dev/null && break; sleep 0.2; done

echo "== net, with the hooks"
DYLD_INSERT_LIBRARIES=$DYLIB ONCORD_PORT=$PORT ONCORD_CA=$CA ONCORD_DEBUG=1 /tmp/oncord-smoke net

echo "== net, hooks but no ONCORD_CA: the proxy's certificate must be refused"
set +e
DYLD_INSERT_LIBRARIES=$DYLIB ONCORD_PORT=$PORT /tmp/oncord-smoke net
rc=$?
set -e
[ $rc -eq 2 ] || { echo "FAIL: expected an untrusted certificate (exit 2), got $rc"; exit 1; }

echo "== keychain"
# a throwaway default keychain, so nothing asks for a password
security create-keychain -p ci oncord-ci.keychain
security list-keychains -d user -s oncord-ci.keychain
security default-keychain -s oncord-ci.keychain
security unlock-keychain -p ci oncord-ci.keychain
security set-keychain-settings oncord-ci.keychain
set +e
/tmp/oncord-smoke keychain
echo "(without the hooks that should fail: exit $?)"
set -e
DYLD_INSERT_LIBRARIES=$DYLIB /tmp/oncord-smoke keychain

kill $MITM 2>/dev/null || true
wait $MITM 2>/dev/null || true

[ "${1:-}" = "phoenix" ] || { echo "ALL MACOS SMOKE TESTS PASSED"; exit 0; }

echo "== the real Phoenix"
ARCH=$(uname -m); [ "$ARCH" = arm64 ] || ARCH=x64
WORK=$(mktemp -d)
URL=$(curl -fsSL "https://updates.discord.com/distributions/phoenix/manifests/latest?channel=stable&platform=osx&arch=$ARCH" |
      .venv/bin/python -c 'import json,sys; print(json.load(sys.stdin)["full"]["url"])')
echo "$URL"
curl -fsSL "$URL" -o "$WORK/full.distro"
.venv/bin/python -c 'import brotli,sys; open(sys.argv[2],"wb").write(brotli.decompress(open(sys.argv[1],"rb").read()))' \
    "$WORK/full.distro" "$WORK/full.tar"
mkdir "$WORK/x" && tar xf "$WORK/full.tar" -C "$WORK/x"
codesign -dv "$WORK/x/files/Discord.app" 2>&1 | grep -E 'flags|TeamIdentifier' || true

echo "== oncord's Settings menu fits this Phoenix"
if [ "$ARCH" = arm64 ]; then
    .venv/bin/python tests/check_native.py "$WORK/x/files/Discord.app/Contents/MacOS/Discord"
fi

# ONCORD_NATIVE_SELFTEST: oncord clicks a plugin's switch from inside Phoenix (macos/native_mac.c)
# and logs what the proxy did
ONCORD_PHOENIX="$WORK/x/files/Discord.app" ONCORD_DEBUG=1 ONCORD_NATIVE_SELFTEST=1 bash macos/oncord
COPY=$(ls -d "$DATA"/phoenix/*/Discord.app)
codesign -dv "$COPY" 2>&1 | grep -E 'flags|Signature' || true
ok=0
for _ in $(seq 60); do
    grep -q '\[oncord\] resolve discord.com' "$DATA/phoenix.log" 2>/dev/null && { ok=1; break; }
    sleep 1
done
sleep 10
echo "---- phoenix.log (oncord lines and errors)"
grep -E '\[oncord\]|rror|panic|Killed' "$DATA/phoenix.log" | head -40 || true
echo "---- oncord.log"
tail -20 "$DATA/oncord.log" 2>/dev/null || true
PID=$(pgrep -f "$DATA/phoenix/.*/Contents/MacOS/Discord" | head -1 || true)
echo "Phoenix pid: ${PID:-none}"
[ -n "$PID" ] || { echo "FAIL: Phoenix isn't running"; tail -50 "$DATA/phoenix.log"; exit 1; }
[ $ok = 1 ] || { echo "FAIL: Phoenix never resolved discord.com through oncord"; tail -50 "$DATA/phoenix.log"; exit 1; }
grep -q 'trusting the proxy' "$DATA/phoenix.log" || { echo "FAIL: no TLS through the proxy"; exit 1; }
if [ "$ARCH" = arm64 ]; then
    for _ in $(seq 30); do [ "$(grep -c 'selftest: .* again:' "$DATA/phoenix.log")" -ge 1 ] && break; sleep 1; done
    echo "---- oncord's Settings menu"
    grep -E 'native|selftest' "$DATA/phoenix.log" || true
    for want in 'native: Phoenix 2\.0\.' 'native: hooked settings' 'native: menu: hooked the sidebar' \
                'native: page title: oncord' 'native: platforms: hooked display names' 'selftest: .* (on|off): the proxy agreed' 'selftest: .* again: the proxy agreed'; do
        grep -qE "$want" "$DATA/phoenix.log" || { echo "FAIL: no '$want' in phoenix.log"; exit 1; }
    done
    ! grep -q 'selftest: .*FAILED' "$DATA/phoenix.log" || { echo "FAIL: a switch didn't reach the proxy"; exit 1; }
    APID=$(head -1 "$HOME/.config/oncord/native-active" 2>/dev/null || true)
    ps -o command= -p "${APID:-0}" | grep -q 'MacOS/Discord' || { echo "FAIL: native-active isn't a running Phoenix"; exit 1; }
    echo "---- native-state.txt"
    head -5 "$HOME/.config/oncord/native-state.txt"
fi
screencapture -x "$WORK/phoenix.png" 2>/dev/null && cp "$WORK/phoenix.png" "$ROOT/phoenix-ci.png" || true
kill "$PID"
[ "$ARCH" = arm64 ] || { echo "ALL MACOS SMOKE TESTS PASSED (with Phoenix)"; exit 0; }

echo "== oncord's pages, drawn in the sign-in form's place (ONCORD_NATIVE_SHOWCASE)"
# Signed out, Settings can't open: the showcase draws oncord's page in the sign-in form's place. On
# Plugins the first switch is flipped with the keyboard (Tab, Space): the proxy must apply it.
CFG=$HOME/.config/oncord
stop_phoenix() {
    pkill -f "$DATA/phoenix/.*/Contents/MacOS/Discord" 2>/dev/null || true
    for _ in $(seq 20); do pgrep -f "$DATA/phoenix/.*/Contents/MacOS/Discord" >/dev/null || break; sleep 0.5; done
}
front() {   # Phoenix in front (it opens the browser to sign in), as big as the screen
    pkill -x Safari 2>/dev/null || true
    osascript -e 'tell application "System Events" to set frontmost of (first process whose unix id is '"$1"') to true' 2>&1 || true
    osascript -e 'tell application "System Events" to tell (first process whose unix id is '"$1"')
        set position of window 1 to {0, 25}
        set size of window 1 to {1024, 740}
    end tell' 2>&1 || true
}
failed=0
tab=-1
for name in about plugins switch themes updater backup; do
    open=
    if [ $name = switch ]; then open=AddAttachments; else tab=$((tab + 1)); fi   # its settings, on the same tab
    stop_phoenix
    from=$(wc -l <"$DATA/phoenix.log")
    ONCORD_PHOENIX="$WORK/x/files/Discord.app" ONCORD_DEBUG=1 ONCORD_NATIVE_SHOWCASE=$tab \
        ONCORD_NATIVE_SHOWCASE_OPEN=$open bash macos/oncord >/dev/null
    shown=0
    for _ in $(seq 60); do
        tail -n +"$((from + 1))" "$DATA/phoenix.log" | grep -q "showcase: oncord's page" && { shown=1; break; }
        sleep 1
    done
    tail -n +"$((from + 1))" "$DATA/phoenix.log" | grep -E 'showcase|native page|platforms' || true
    [ $shown = 1 ] || { echo "FAIL: the $name page wasn't drawn"; failed=1; continue; }
    sleep 10   # let it draw
    PID=$(pgrep -f "$DATA/phoenix/.*/Contents/MacOS/Discord" | head -1 || true)
    if [ -z "$PID" ] || tail -n +"$((from + 1))" "$DATA/phoenix.log" | grep 'native crash'; then
        echo "FAIL: Phoenix crashed on the $name page"; failed=1; continue
    fi
    front "$PID"
    sleep 3
    screencapture -x "$ROOT/oncord-$name.png" || true
    [ $name = switch ] || continue
    # only Back comes before the switch, and a press can take the focus away: one Tab further each time
    grep '^[^@%#]' "$CFG/native-state.txt" >"$WORK/plugins-before"
    after=
    for tabs in $(seq 8); do
        for _ in $(seq "$tabs"); do
            osascript -e 'tell application "System Events" to key code 48' 2>&1 || true   # Tab
        done
        sleep 1
        osascript -e 'tell application "System Events" to key code 49' 2>&1 || true   # Space
        for _ in $(seq 5); do
            sleep 1
            after=$(grep '^[^@%#]' "$CFG/native-state.txt" | grep -vxFf "$WORK/plugins-before" | head -1 || true)
            [ -n "$after" ] && break 2
        done
    done
    echo "native-state.txt, flipped: $after"
    screencapture -x "$ROOT/oncord-plugins-toggled.png" || true
    if [ -z "$after" ]; then
        echo "FAIL: flipping a switch with the keyboard didn't reach the proxy"; failed=1
    else
        echo "${after%%$'\t'*} turned $(echo "$after" | cut -f2 | sed 's/1/on/;s/0/off/') through the proxy"
    fi
done
stop_phoenix
[ $failed = 0 ] || exit 1
echo "ALL MACOS SMOKE TESTS PASSED (with Phoenix)"
