# SPDX-License-Identifier: GPL-3.0-or-later
# shellcheck shell=bash
# Shared by the Linux launcher (oncord) and the macOS one (macos/oncord), which set ONCORD_DIR and
# define phoenix_pids. Works in the bash 3.2 that macOS ships.

case "$(uname -s)" in
    Darwin) ONCORD_MAC=1 ;;
    *) ONCORD_MAC=0 ;;
esac

# the same folders as core/paths.py; ":-" also treats an empty XDG_DATA_HOME as unset
DATA=${XDG_DATA_HOME:-$HOME/.local/share}/oncord
PORT=${ONCORD_PORT:-47443}
mkdir -p "$DATA"   # core/paths.py keeps other users out of it, also of an older oncord's

# the one a release brings, or the .venv that install.sh made
PYTHON_BIN=$ONCORD_DIR/python/bin
[ -x "$PYTHON_BIN/python" ] || PYTHON_BIN=$ONCORD_DIR/.venv/bin
OWN_PYTHON=0
[ "$PYTHON_BIN" = "$ONCORD_DIR/.venv/bin" ] || OWN_PYTHON=1

# for what needs only the standard library, so a broken .venv doesn't matter. -s: no packages from
# ~/.local
run_python() {
    if [ $OWN_PYTHON = 1 ]; then SSL_CERT_FILE=$(certificates) "$PYTHON_BIN/python" -s "$@"
    elif [ -x /usr/bin/python3 ] && [ "$ONCORD_MAC" = 0 ]; then /usr/bin/python3 "$@"
    elif [ -x "$PYTHON_BIN/python" ]; then "$PYTHON_BIN/python" "$@"
    else python3 "$@"; fi
}

# Its place differs, and only the system's own Python knows it.
certificates() {
    local file
    for file in "${SSL_CERT_FILE:-}" /etc/ssl/certs/ca-certificates.crt /etc/pki/tls/certs/ca-bundle.crt \
                /etc/ssl/ca-bundle.pem /etc/ssl/cert.pem; do
        if [ -f "$file" ]; then echo "$file"; return 0; fi
    done
}

# Programs have the logs open for appending, so a big one is copied and emptied, never moved.
trim_logs() {
    local log
    find "$DATA" -maxdepth 1 -type f -name '*.log' -size +5000k 2>/dev/null | while IFS= read -r log; do
        tail -c 5000000 "$log" >"$log.1" && : >"$log"
    done || true
}
trim_logs

CANARY_WORKS=0   # the switch for Discord Canary
NO_CANARY="oncord doesn't work with Discord Canary yet: it needs Phoenix in the normal Discord or Discord PTB."
canary_works() { [ "$CANARY_WORKS" = 1 ] || [ "${ONCORD_CANARY:-}" = 1 ]; }

# As in core/discord_installs.py: the normal one first, then PTB. Empty without launcher.json.
recorded_discord() {
    [ -f "$DATA/launcher.json" ] || return 0
    local key
    key=$(sed -n 's/^ *"discord": "\([a-z]*\)".*/\1/p' "$DATA/launcher.json" | head -1)
    echo "${key:-stable}"
}

# Best first. None after the recorded Discord while that is still there: a normal Discord that just
# lost its Phoenix never becomes a Canary.
discords_to_try() {
    local before key
    before=$(recorded_discord)
    for key in stable ptb canary; do
        if [ "$key" = canary ] && ! canary_works; then break; fi
        echo "$key"
        if [ "$key" = "$before" ] && [ -d "$1/$(discord_data "$key")" ]; then break; fi
    done
}
discord_data() { case $1 in stable) echo discord ;; *) echo "discord$1" ;; esac }

# A Discord before the recorded one has Phoenix now: its shortcuts open oncord from here on, and the
# other's are as they were.
move_shortcuts() {
    local before
    before=$(recorded_discord)
    if [ -z "$before" ] || [ "$before" = "$1" ]; then return 0; fi
    run_python "$ONCORD_DIR/core/launcher.py" follow >/dev/null 2>&1 || true
}

# an oncord that used Canary was here, so its shortcuts are its own again
leave_canary() { if [ "$(recorded_discord)" = canary ] && ! canary_works; then move_shortcuts ""; fi; }

phoenix_running() { [ -n "$(phoenix_pids)" ]; }

# Started from an icon or by the proxy nobody sees our output, so it is also a desktop notification.
tell() {
    echo "oncord: ${1#oncord }" >&2
    if [ -t 2 ] || [ -n "${ONCORD_NO_DIALOG:-}" ]; then return 0; fi
    echo "$(date '+%F %T') $1" >>"$DATA/launcher.log" || true
    if command -v notify-send >/dev/null; then
        notify-send -a oncord oncord "$1" >/dev/null 2>&1 </dev/null &
    elif command -v osascript >/dev/null; then
        osascript -e 'on run a' -e 'display notification (item 1 of a) with title "oncord"' -e 'end run' "$1" \
            >/dev/null 2>&1 </dev/null &
    fi
    return 0
}

port_open() { (exec 3<>"/dev/tcp/127.0.0.1/$PORT") 2>/dev/null; }

# mitmproxy opens its port before the addon has loaded, so wait for native-ready, which the addon
# writes
READY=${XDG_CONFIG_HOME:-$HOME/.config}/oncord/native-ready
proxy_ready() { [ -s "$READY" ] && port_open; }

# For up to 10 s. Both always return 0, so `set -e` never stops on them.
wait_until() { local _i; for _i in $(seq 200); do "$@" && return 0; sleep 0.05; done; return 0; }
wait_while() { local _i; for _i in $(seq 50); do "$@" || return 0; sleep 0.2; done; return 0; }

# The version plus the newest Python file's time. The proxy writes "PID STAMP" to proxy-stamp.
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

# The proxy stops by itself once no Phoenix has been running for 30 seconds. It isn't tied to the
# first Phoenix process, because Phoenix sometimes restarts itself.
run_proxy_daemon() {
    # mitmproxy would write every TLS key there, and fail each connection if it can't
    unset SSLKEYLOGFILE MITMPROXY_SSLKEYLOGFILE
    run_mitm
    trap 'kill $MITM 2>/dev/null' EXIT
    local idle=-20 ticks=0 code   # 20 s more for Phoenix to start
    while :; do
        if ! kill -0 $MITM 2>/dev/null; then
            code=0; wait $MITM || code=$?
            may_run_again "$code" || break
            run_mitm
        fi
        sleep 1
        ticks=$((ticks + 1))
        [ $((ticks % 5)) = 0 ] || continue
        if phoenix_running; then idle=0; else idle=$((idle + 5)); fi
        [ $idle -ge 30 ] && break
        trim_logs
    done
    exit 0
}

run_mitm() {
    echo "$$ $(code_stamp)" > "$DATA/proxy-stamp"
    if [ $OWN_PYTHON = 1 ]; then SSL_CERT_FILE=$(certificates); export SSL_CERT_FILE; fi
    # becomes the proxy itself (same PID)
    "$PYTHON_BIN/python" -s "$ONCORD_DIR/core/proxy_args.py" "$DATA/mitmproxy" "$PORT" "$ONCORD_DIR/core/oncord.py" &
    MITM=$!   # global: the EXIT trap runs after run_proxy_daemon has returned
}

# Did the proxy crash (killed by a signal, but not asked to stop), at most 3 times in 5 minutes?
CRASHES=0
CRASHES_SINCE=0
may_run_again() {
    case $1 in 129|130|143) return 1 ;; esac   # HUP, INT, TERM
    [ "$1" -gt 128 ] || return 1
    if [ $((SECONDS - CRASHES_SINCE)) -ge 300 ]; then CRASHES=0; CRASHES_SINCE=$SECONDS; fi
    CRASHES=$((CRASHES + 1))
    if [ $CRASHES -gt 3 ]; then
        echo "$(date '+%F %T') oncord: the proxy keeps crashing (signal $(($1 - 128))), not starting it again"
        return 1
    fi
    echo "$(date '+%F %T') oncord: the proxy crashed (signal $(($1 - 128))), starting it again"
}

# close_for_restart PROXY_PID (`oncord --restart`, from the proxy: Restart Discord, Apply Update)
close_for_restart() {
    local old_proxy=${1:-} daemon=""
    kill $(phoenix_pids) 2>/dev/null || true
    wait_while phoenix_running
    if phoenix_running; then   # it hangs
        kill -9 $(phoenix_pids) 2>/dev/null || true
        wait_while phoenix_running
    fi
    if phoenix_running; then
        tell "Discord didn't close. End it in your system monitor, then open oncord."
        exit 1
    fi
    [ -n "$old_proxy" ] || return 0
    # its daemon first, or a crash while stopping would start it again
    daemon=$(ps -o ppid= -p "$old_proxy" 2>/dev/null | tr -d ' ' || true)
    if [ -n "$daemon" ] && ps -o args= -p "$daemon" | grep -q -- --proxy-daemon; then
        kill "$daemon" 2>/dev/null || true
    fi
    kill "$old_proxy" 2>/dev/null || true
    wait_while port_open
    if port_open; then
        kill -9 "$old_proxy" 2>/dev/null || true
        wait_while port_open
    fi
}

# Sets old_pid. No stamp: not known to be ours.
old_pid=""
proxy_is_stale() {
    local old_stamp=""
    port_open || return 1
    if [ -f "$DATA/proxy-stamp" ]; then read -r old_pid old_stamp < "$DATA/proxy-stamp" || true; fi
    [ -n "$old_pid" ] && [ "$old_stamp" != "$(code_stamp)" ]
}

# After an update, a proxy left from before Discord's restart would keep its old code.
restart_stale_proxy() {
    if phoenix_running || ! proxy_is_stale; then return 0; fi
    echo "oncord: the proxy runs older code, restarting it"
    pkill -P "$old_pid" 2>/dev/null || true
    kill "$old_pid" 2>/dev/null || true
    wait_while port_open
}

# Starts `SELF --proxy-daemon` detached unless a proxy already listens. macOS has no setsid, so
# nohup and disown.
start_proxy() {
    { mkdir -p "$DATA/update" && touch "$DATA/update/opened"; } || true   # core/updater.py looks for a new version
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
    wait_until proxy_ready   # at most 10 s: Discord starts anyway, with the state of before
    port_open
}
