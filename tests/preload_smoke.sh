#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# The preload library's network hooks: discord.com must resolve to oncord's fake address, and a
# connection to it must arrive at ONCORD_PORT.
#   tests/preload_smoke.sh preload/oncord_preload.so
set -euo pipefail
LIB=$(readlink -f "$1")
file "$LIB"
out=$(LD_PRELOAD=$LIB getent ahosts discord.com | head -1)
echo "discord.com -> $out"
[[ $out == 127.77.0.1* ]] || { echo "FAIL: discord.com wasn't redirected"; exit 1; }
LIB=$LIB python3 - <<'PY'
import os, socket, subprocess, sys
srv = socket.socket()
srv.bind(("127.0.0.1", 0))
srv.listen()
srv.settimeout(10)
port = srv.getsockname()[1]
env = dict(os.environ, LD_PRELOAD=os.environ["LIB"], ONCORD_PORT=str(port))
child = subprocess.Popen([sys.executable, "-c",
    "import socket; socket.create_connection(('discord.com', 443), timeout=5).sendall(b'oncord')"], env=env)
conn, _ = srv.accept()
data = conn.recv(16)
child.wait(10)
print("connection to discord.com:443 arrived at the proxy port:", data)
sys.exit(0 if data == b"oncord" and child.returncode == 0 else 1)
PY
echo "preload smoke test passed"
