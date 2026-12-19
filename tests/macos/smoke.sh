#!/bin/bash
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

ONCORD_PHOENIX="$WORK/x/files/Discord.app" ONCORD_DEBUG=1 bash macos/oncord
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
screencapture -x "$WORK/phoenix.png" 2>/dev/null && cp "$WORK/phoenix.png" "$ROOT/phoenix-ci.png" || true
kill "$PID"
echo "ALL MACOS SMOKE TESTS PASSED (with Phoenix)"
