# SPDX-License-Identifier: GPL-3.0-or-later
"""oncord sends an event while only a part of Discord's next message is here."""

import json
import random
import sys
import zlib
from pathlib import Path

import wsproto
from compression import zstd
from mitmproxy import options
from mitmproxy.connection import ConnectionState
from mitmproxy.http import Headers
from mitmproxy.proxy import commands, context, events
from mitmproxy.proxy.layers import websocket as layer
from mitmproxy.test import tflow
from mitmproxy.websocket import WebSocketMessage
from wsproto.frame_protocol import Opcode

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "core"))
import gateway  # noqa: E402
import injector  # noqa: E402
from gateway_codec import GatewayStream  # noqa: E402

injector.remember_loop = lambda: None


class Discord:
    """Sends one compressed stream, like Discord."""

    def __init__(self, compress):
        self.stream = GatewayStream(compress)
        self.ws = wsproto.Connection(wsproto.ConnectionType.SERVER)

    def send(self, n):
        text = json.dumps({"op": 0, "s": n, "t": "X", "d": random.randbytes(300).hex()})
        return self.ws.send(wsproto.events.BytesMessage(self.stream.encode(text.encode())))


def run(compress, held):
    flow = tflow.twebsocketflow(messages=False)
    flow.response.headers = Headers()
    flow.metadata["oncord_gw"] = GatewayStream(compress)
    ctx = context.Context(flow.client_conn, options.Options())
    ctx.server = flow.server_conn
    ctx.client.state = ctx.server.state = ConnectionState.OPEN
    proxy, phoenix = layer.WebsocketLayer(ctx, flow), wsproto.Connection(wsproto.ConnectionType.CLIENT)
    inflate = zstd.ZstdDecompressor() if compress == "zstd-stream" else zlib.decompressobj()
    seen, parts = [], []

    def feed(event):
        for command in proxy.handle_event(event):
            if isinstance(command, layer.WebsocketMessageHook):
                gateway.websocket_message(flow)
            if isinstance(command, commands.StartHook):
                feed(events.HookCompleted(command))
            elif isinstance(command, commands.SendData):
                phoenix.receive_data(command.data)
                for got in phoenix.events():
                    parts.append(got.data)
                    if got.message_finished:
                        payload = json.loads(inflate.decompress(b"".join(parts)))
                        seen.append(payload["s"] if payload["op"] == 0 else "ours")
                        parts.clear()

    def ours():
        mark = injector.INJECT_MARK + b'{"op":9,"d":false}'
        if held:
            held_event = type("Held", (), {"raw": b'{"op":9,"d":false}', "ready": False})()
            flow.metadata.setdefault("oncord_held", {}).setdefault("5", injector.collections.deque()).append(held_event)
            mark = injector.HELD_MARK + b"5"
        feed(layer.WebSocketMessageInjected(flow, WebSocketMessage(Opcode.BINARY, False, mark)))

    discord = Discord(compress)
    feed(events.Start())
    first, second, third = discord.send(1), discord.send(2), discord.send(3)
    feed(events.DataReceived(ctx.server, first))
    feed(events.DataReceived(ctx.server, second[:20]))
    ours()
    feed(events.DataReceived(ctx.server, second[20:40]))
    ours()
    feed(events.DataReceived(ctx.server, second[40:] + third))
    ours()
    assert seen == [1, "ours", "ours", 2, 3, "ours"], (compress, held, seen)


for compress in ("zstd-stream", "zlib-stream"):
    for held in (False, True):
        run(compress, held)
print("inject midway ok")
