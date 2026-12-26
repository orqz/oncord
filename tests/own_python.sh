#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# own_python.sh RELEASE [SCRIPT]: installs and starts an unpacked Linux release where there is no
# Python, no make and no compiler. Then it runs SCRIPT there, with its folder as /scripts.
# An empty root with its own home, processes and network: nothing of yours can be reached or
# changed.
set -euo pipefail

if [[ ${1:-} == --inside ]]; then
    unset SSL_CERT_FILE LD_LIBRARY_PATH ${!XDG_*}   # GitHub sets XDG_CONFIG_HOME
    export HOME=/home/user XDG_RUNTIME_DIR=/nonexistent ONCORD_PORT=47655 PATH=/usr/bin
    cd "$HOME"
    fail() { echo "FAIL: $1" >&2; tail -n 20 "$HOME"/.local/share/oncord/*.log >&2 2>/dev/null || true; exit 1; }
    for tool in python python3 make cc gcc clang pip; do
        if command -v $tool; then fail "$tool is here"; fi
    done
    app=$HOME/.local/share/oncord/app
    mkdir -p "$app.new" .config/discord/phoenix-9.9.9/bin
    cp -a /release/. "$app.new/"
    # Not under the real one's name: another oncord on this computer would take it for a Discord
    # that is open.
    cp /usr/bin/sleep .config/discord/phoenix-9.9.9/bin/DiscordDevelopment

    bash "$app.new/install.sh" --prepare "$app" || fail "--prepare"
    mv "$app.new" "$app"
    bash "$app/install.sh" --update --prepared || fail "install.sh"
    [[ ! -e $app/.venv ]] || fail "it made a .venv"

    began=${EPOCHREALTIME/./}
    .local/bin/oncord 60 || fail "the start"
    took=$(((${EPOCHREALTIME/./} - began) / 1000))
    (exec 3<>/dev/tcp/127.0.0.1/$ONCORD_PORT) || fail "no proxy"
    [[ -s .config/oncord/native-ready ]] || fail "the addon didn't load"
    proxy=$(pgrep -f 'proxy_run.*--listen-host')
    [[ $(readlink "/proc/$proxy/exe") == "$app/python/bin/"* ]] || fail "the proxy runs with another Python"
    ! grep -iE "error|traceback" .local/share/oncord/proxy.log || fail "errors in proxy.log"
    echo "started in $took ms, the proxy takes $(($(awk '/^Rss/ {print $2}' "/proc/$proxy/smaps_rollup") / 1024)) MB"

    .local/bin/oncord inject >/dev/null && grep -q "$app/oncord" .local/share/applications/discord.desktop || fail "inject"
    .local/bin/oncord uninject >/dev/null && [[ ! -e .local/share/applications/discord.desktop ]] || fail "uninject"
    if [[ -n ${2:-} ]]; then . "/scripts/$2"; fi
    echo "own python ok"
    exit 0
fi

release=$(readlink -f "$1")
script=${2:+$(readlink -f "$2")}
self=$(readlink -f "$0")
[[ -x $release/python/bin/python ]] || { echo "$release brings no Python" >&2; exit 1; }
if [[ -z ${ONCORD_IN_UNSHARE:-} ]]; then
    export ONCORD_IN_UNSHARE=1
    alone="--mount --pid --net --ipc --uts --fork --kill-child"
    if unshare --user --map-root-user $alone true 2>/dev/null; then exec unshare --user --map-root-user $alone bash "$self" "$@"; fi
    exec sudo ONCORD_IN_UNSHARE=1 unshare $alone bash "$self" "$@"   # where users can't make namespaces (Ubuntu)
fi

root=$(mktemp -d)
mount -t tmpfs -o size=2g tmpfs "$root"
mkdir -p "$root"/{usr/bin,usr/lib,proc,dev,tmp,home/user,release,etc/ssl/certs}
for tool in awk basename bash cat chmod cp cut date dirname env find grep head id ln ls mkdir mktemp mv od pgrep pkill ps \
            readlink rm sed seq setsid sh sleep sort stat tail tar gzip touch tr true uname wc sha256sum sync; do
    cp -L "$(PATH=/usr/bin:/bin type -P $tool)" "$root/usr/bin/$tool"
done
mount --bind /usr/lib "$root/usr/lib"
for lib in lib lib64 bin; do
    if [[ -L /$lib ]]; then ln -s "$(readlink "/$lib")" "$root/$lib"; else mkdir "$root/$lib"; mount --bind "/$lib" "$root/$lib"; fi
done
if [[ -d /usr/lib64 && ! -L /usr/lib64 ]]; then mkdir "$root/usr/lib64"; mount --bind /usr/lib64 "$root/usr/lib64"; fi
for python in /usr/lib/python3*; do mount -t tmpfs tmpfs "$root$python"; done
cp -L /etc/ssl/certs/ca-certificates.crt "$root/etc/ssl/certs/"
if [[ -f /etc/ld.so.cache ]]; then cp /etc/ld.so.cache "$root/etc/"; fi
echo "root:x:0:0::/home/user:/bin/bash" > "$root/etc/passwd"
for node in null zero urandom random; do touch "$root/dev/$node"; mount --bind "/dev/$node" "$root/dev/$node"; done
ln -s /proc/self/fd "$root/dev/fd"
mount -t proc proc "$root/proc"
mount --bind "$release" "$root/release"
cp "$self" "$root/self"
if [[ -n $script ]]; then mkdir "$root/scripts"; mount --bind "$(dirname "$script")" "$root/scripts"; fi
ip link set lo up 2>/dev/null || true
chroot "$root" /usr/bin/bash /self --inside ${script:+"$(basename "$script")"}
