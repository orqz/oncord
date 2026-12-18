import asyncio, json, os, ssl, sys, zlib
from compression import zstd
import websockets

PORT = int(os.environ.get("ONCORD_PORT", 47443))
BUNDLE = os.path.expanduser("~/.local/share/oncord/ca-bundle.pem")

async def check(compress):
    ctx = ssl.create_default_context(cafile=BUNDLE)
    q = "v=9&encoding=json" + (f"&compress={compress}" if compress else "")
    sock_host = ("127.0.0.1", PORT)
    import socket
    raw = socket.create_connection(sock_host)
    async with websockets.connect(f"wss://gateway.discord.gg/?{q}", sock=raw, ssl=ctx,
                                  server_hostname="gateway.discord.gg") as ws:
        data = await asyncio.wait_for(ws.recv(), 10)
        if compress == "zstd-stream":
            text = zstd.ZstdDecompressor().decompress(data)
        elif compress == "zlib-stream":
            text = zlib.decompressobj().decompress(data)
        else:
            text = data
        hello = json.loads(text)
        assert hello["op"] == 10, hello
        await ws.send(json.dumps({"op": 1, "d": None}))
        print(f"{compress or 'none':12} HELLO ok, interval={hello['d']['heartbeat_interval']}")

async def main():
    for c in ("zstd-stream", "zlib-stream", None):
        await check(c)
asyncio.run(main())
