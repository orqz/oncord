# SPDX-License-Identifier: GPL-3.0-or-later
"""core/proxy_run.py: the parts of mitmproxy that oncord needs are there and work, the others aren't loaded."""

import json
import socket
import ssl
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "core"))
import proxy_args

ADDON = """
import json, sys
from mitmproxy import ctx, http

def running():
    parts = [m.rpartition(".")[2] for m in sys.modules if m.startswith("mitmproxy.addons.")]
    options = {k: getattr(ctx.options, k) for k in ("connection_strategy", "keep_host_header", "listen_host")}
    print(json.dumps([parts, options, "inject.websocket" in ctx.master.commands.commands]), flush=True)

def server_connect(data):
    print("asked for", data.server.address[0], flush=True)

def request(flow):
    flow.response = http.Response.make(200, flow.request.host_header.encode())
"""

with tempfile.TemporaryDirectory() as tmp, socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    addon = Path(tmp, "addon.py")
    addon.write_text(ADDON)
    proxy = subprocess.Popen(proxy_args.command(Path(tmp, "ca"), port, addon), stdout=subprocess.PIPE, text=True)
    try:
        parts, options, can_inject = json.loads(proxy.stdout.readline())
        assert not {"onboarding", "proxyauth", "serverplayback", "savehar"} & set(parts), parts
        assert options == {"connection_strategy": "lazy", "keep_host_header": True, "listen_host": "127.0.0.1"}, options
        assert can_inject
        assert Path(tmp, "ca", "mitmproxy-ca-cert.pem").exists()
        ours = ssl.create_default_context(cafile=Path(tmp, "ca", "mitmproxy-ca-cert.pem"))
        with (
            socket.create_connection(("127.0.0.1", port), timeout=20) as plain,
            ours.wrap_socket(plain, server_hostname="cdn.discordapp.com") as tls,
        ):
            tls.sendall(b"GET /a HTTP/1.1\r\nHost: cdn.discordapp.com\r\nConnection: close\r\n\r\n")
            answer = b"".join(iter(lambda: tls.recv(4096), b""))
        assert answer.startswith(b"HTTP/1.1 200") and answer.endswith(b"cdn.discordapp.com"), answer
    finally:
        proxy.terminate()
        said = proxy.communicate(timeout=20)[0]
    assert "asked for" not in said, said
print("proxy run ok")
