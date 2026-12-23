# SPDX-License-Identifier: GPL-3.0-or-later
# shellcheck shell=bash
# What the Linux launcher (oncord) and the macOS one (macos/oncord) share. Sourced, not run, with
# ONCORD_DIR set. Before calling the proxy functions the launcher defines phoenix_running, which
# differs per OS.
#
# Written for the bash 3.2 that macOS ships, and for `set -euo pipefail`.

case "$(uname -s)" in
    Darwin) ONCORD_MAC=1 ;;
    *) ONCORD_MAC=0 ;;
esac

# the same folders as core/paths.py; ":-" also treats an empty XDG_DATA_HOME as unset
DATA=${XDG_DATA_HOME:-$HOME/.local/share}/oncord
PORT=${ONCORD_PORT:-47443}
mkdir -p "$DATA"   # core/paths.py keeps other users out of it, also of an older oncord's

# Shorten each log over 5 MB to its end, kept as NAME.log.1. Programs have the logs open for
# appending, so the file is copied and emptied, never moved.
trim_logs() {
    local log
    find "$DATA" -maxdepth 1 -type f -name '*.log' -size +5000k 2>/dev/null | while IFS= read -r log; do
        tail -c 5000000 "$log" >"$log.1" && : >"$log"
    done || true
}
trim_logs

port_open() { (exec 3<>"/dev/tcp/127.0.0.1/$PORT") 2>/dev/null; }

# mitmproxy opens its port before the addon has loaded, so wait for native-ready, which the addon
# writes.
READY=${XDG_CONFIG_HOME:-$HOME/.config}/oncord/native-ready
proxy_ready() { port_open && [ -s "$READY" ]; }

# wait_until CMD... / wait_while CMD...: run CMD every 0.2 s until it succeeds / fails, for up to 10
# s. Both always return 0, so `set -e` never stops on them.
wait_until() { local _i; for _i in $(seq 50); do "$@" && return 0; sleep 0.2; done; return 0; }
wait_while() { local _i; for _i in $(seq 50); do "$@" || return 0; sleep 0.2; done; return 0; }

# Which code a proxy runs: the version plus the newest Python file's time. The proxy writes "PID
# STAMP" to proxy-stamp when it starts.
newest_py_time() {
    if [ "$ONCORD_MAC" = 1 ]; then   # BSD find has no -printf
        find "$ONCORD_DIR/core" "$ONCORD_DIR/plugins" -name '*.py' -exec stat -f %m {} +
    else
        find "$ONCORD_DIR/core" "$ONCORD_DIR/plugins" -name '*.py' -printf '%T@\n'
    fi 2>/dev/null | sort -n | tail -1
}
code_stamp() {
    echo "$(cat "$ONCORD_DIR/VERSION" 2>/dev/null)-$(newest_py_time)"
}

# `oncord --proxy-daemon`: the proxy stops by itself once no Phoenix has been running for 30
# seconds. It isn't tied to the first Phoenix process, because Phoenix sometimes restarts itself.
run_proxy_daemon() {
    echo "$$ $(code_stamp)" > "$DATA/proxy-stamp"
    # with SSLKEYLOGFILE mitmproxy would write every TLS key there, and fail each connection if it
    # can't
    unset SSLKEYLOGFILE MITMPROXY_SSLKEYLOGFILE
    # becomes mitmdump itself (same PID)
    "$ONCORD_DIR/.venv/bin/python" "$ONCORD_DIR/core/proxy_args.py" "$ONCORD_DIR/.venv/bin/mitmdump" \
        "$DATA/mitmproxy" "$PORT" "$ONCORD_DIR/core/oncord.py" &
    MITM=$!   # global: the EXIT trap runs after this function has returned
    trap 'kill $MITM 2>/dev/null' EXIT
    sleep 20  # give Phoenix time to start
    local idle=0
    while kill -0 $MITM 2>/dev/null; do
        if phoenix_running; then idle=0; else idle=$((idle + 5)); fi
        [ $idle -ge 30 ] && break
        trim_logs
        sleep 5
    done
    exit 0
}

# After an update, a proxy left from before Discord's restart would keep its old code. With no
# Phoenix open nothing uses it: stop it and start a new one.
restart_stale_proxy() {
    if ! port_open || phoenix_running; then return 0; fi
    local old_pid="" old_stamp=""
    if [ -f "$DATA/proxy-stamp" ]; then read -r old_pid old_stamp < "$DATA/proxy-stamp" || true; fi
    if [ "$old_stamp" = "$(code_stamp)" ]; then return 0; fi
    echo "oncord: the proxy runs older code, restarting it"
    if [ -z "$old_pid" ]; then old_pid=$(pgrep -u "$USER" -f -- "--proxy-daemon" | head -1 || true); fi
    if [ -n "$old_pid" ]; then
        pkill -P "$old_pid" 2>/dev/null || true
        kill "$old_pid" 2>/dev/null || true
    fi
    wait_while port_open
}

# start_proxy SELF: start `SELF --proxy-daemon` detached unless a proxy already listens, and wait
# until it does. macOS has no setsid, so nohup and disown.
start_proxy() {
    if port_open; then
        echo "oncord: proxy already running on :$PORT"
        return 0
    fi
    rm -f "$READY"
    if [ "$ONCORD_MAC" = 1 ]; then
        nohup "$1" --proxy-daemon >>"$DATA/proxy.log" 2>&1 </dev/null &
        disown 2>/dev/null || true
    else
        setsid "$1" --proxy-daemon >>"$DATA/proxy.log" 2>&1 </dev/null &
    fi
    wait_until proxy_ready   # (at most 10 s: Discord starts anyway, with the state of before)
    port_open || { echo "oncord: proxy didn't start, see $DATA/proxy.log" >&2; exit 1; }
}
