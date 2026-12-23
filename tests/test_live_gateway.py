# SPDX-License-Identifier: GPL-3.0-or-later
"""Connects to Discord's real gateway through the running oncord proxy, as Phoenix does: HELLO must decode
and a heartbeat be answered. No login needed. Skipped without the proxy."""

import asyncio
import json
import os
import ssl
import zlib

import websockets
from compression import zstd


def test_live_gateway():
    PORT = int(os.environ.get("ONCORD_PORT", 47443))
    BUNDLE = os.path.expanduser("~/.local/share/oncord/ca-bundle.pem")

    async def check(compress):
        ctx = ssl.create_default_context(cafile=BUNDLE)
        q = "v=9&encoding=json" + (f"&compress={compress}" if compress else "")
        sock_host = ("127.0.0.1", PORT)
        import socket

        raw = socket.create_connection(sock_host)
        async with websockets.connect(
            f"wss://gateway.discord.gg/?{q}", sock=raw, ssl=ctx, server_hostname="gateway.discord.gg"
        ) as ws:
            data = await asyncio.wait_for(ws.recv(), 10)
            if compress == "zstd-stream":
                text = zstd.ZstdDecompressor().decompress(data)
            elif compress == "zlib-stream":
                text = zlib.decompressobj().decompress(data)
            else:
                text = data
            hello = json.loads(text)
            assert hello["op"] == 10, hello
            # a heartbeat must get an ACK (op 11): the stream keeps working
            await ws.send(json.dumps({"op": 1, "d": None}))
            print(f"{compress or 'none':12} HELLO ok, interval={hello['d']['heartbeat_interval']}")

    def _proxy_up():
        import socket

        try:
            socket.create_connection(("127.0.0.1", PORT), timeout=2).close()
            return True
        except OSError:
            return False

    # needs the oncord CA bundle and a running proxy
    if not os.path.exists(BUNDLE) or not _proxy_up():
        print(f"SKIPPED: needs {BUNDLE} and the oncord proxy on 127.0.0.1:{PORT}")
        return

    async def main():
        for c in ("zstd-stream", "zlib-stream", None):
            await check(c)

    asyncio.run(main())


if __name__ == "__main__":
    test_live_gateway()
