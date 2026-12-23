#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Start a second Phoenix with oncord in a headless gamescope (no window), on copies of your Phoenix
# data and oncord settings and through its own test proxy. Then use click.sh.
#
#   tools/phoenix-test/run.sh            start (replaces a running test copy)
#   tools/phoenix-test/run.sh stop       stop the copy and its proxy
#   GDB=cmds.gdb tools/phoenix-test/run.sh   run Phoenix under gdb with that script
set -u
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
T=${ONCORD_TEST_DIR:-$HOME/.cache/oncord/test}
PORT=47444
DATA=$HOME/.local/share/oncord
PHX=$(ls -d "$HOME"/.config/discord/phoenix-*/ | sort -V | tail -1)
mkdir -p "$T"

stop() {
    [[ -f $T/gamescope.pid ]] && kill "$(cat "$T/gamescope.pid")" 2>/dev/null
    [[ -f $T/proxy.pid ]] && kill "$(cat "$T/proxy.pid")" 2>/dev/null
    # only the test copy: it is the Phoenix whose data dir is ours
    for p in $(pgrep -x discord-phoenix); do
        tr '\0' '\n' </proc/$p/environ 2>/dev/null | grep -qx "LIBDISCORD_DATA_DIR=$T/cfg/discord/phoenix" && kill "$p"
    done
    rm -f "$T/gamescope.pid" "$T/proxy.pid"
}
if [[ ${1:-} == stop ]]; then stop; exit 0; fi
stop; sleep 1

# fresh copies of your Phoenix login data and oncord settings
mkdir -p "$T/cfg/discord" "$T/cfg/oncord"
rsync -a --delete --exclude app.lock --exclude app.port "$HOME/.config/discord/phoenix/" "$T/cfg/discord/phoenix/"
cp "$HOME/.config/oncord/settings.json" "$T/cfg/oncord/settings.json" 2>/dev/null

XDG_CONFIG_HOME=$T/cfg setsid "$ROOT/.venv/bin/mitmdump" -q --listen-host 127.0.0.1 \
    --set confdir="$DATA/mitmproxy" --mode "reverse:https://discord.com@$PORT" \
    --set keep_host_header=true -s "$ROOT/core/oncord.py" >"$T/proxy.log" 2>&1 </dev/null &
echo $! >"$T/proxy.pid"
sleep 2
cat "$DATA/mitmproxy/mitmproxy-ca-cert.pem" /etc/ssl/certs/ca-certificates.crt >"$T/ca-bundle.pem"

cat >"$T/inner.sh" <<EOF
#!/bin/sh
export DISCORD_DESKTOP_MULTI_INSTANCE=1 LIBDISCORD_DATA_DIR=$T/cfg/discord/phoenix XDG_CONFIG_HOME=$T/cfg
export ONCORD_PORT=$PORT SSL_CERT_FILE=$T/ca-bundle.pem ONCORD_DEBUG=1 ${ONCORD_NATIVE_PAGE:+ONCORD_NATIVE_PAGE=$ONCORD_NATIVE_PAGE} ${ONCORD_ICON_DUMP:+ONCORD_ICON_DUMP=$ONCORD_ICON_DUMP}
unset WAYLAND_DISPLAY
echo \$DISPLAY >$T/display
if [ -n "${GDB:-}" ]; then
    # exec-wrapper: gdb's program is Phoenix itself (not env), so starti stops in Phoenix
    exec gdb -q -batch -iex "set exec-wrapper env LD_PRELOAD=$ROOT/preload/oncord_preload.so" -x "${GDB:-}" --args $PHX/bin/discord-phoenix
fi
LD_PRELOAD=$ROOT/preload/oncord_preload.so exec $PHX/bin/discord-phoenix
EOF
chmod +x "$T/inner.sh"
setsid gamescope --backend headless -W 1280 -H 720 -w 1280 -h 720 -- "$T/inner.sh" >"$T/phoenix.log" 2>&1 </dev/null &
echo $! >"$T/gamescope.pid"
echo "test copy starting (log: $T/phoenix.log)"
