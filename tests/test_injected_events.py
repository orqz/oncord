# SPDX-License-Identifier: GPL-3.0-or-later
"""Events oncord puts into the gateway's compressed stream. No network."""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
os.environ["ONCORD_NO_NATIVE_BRIDGE"] = "1"  # no bridge thread, no live files
from compression import zstd
from mitmproxy import websocket
from mitmproxy.test import tflow
from wsproto.frame_protocol import Opcode

import oncord

# injected events get compressed in order with real ones
f = tflow.twebsocketflow()
gw = oncord.GatewayStream("zstd-stream")
f.metadata["oncord_gw"] = gw
dz = zstd.ZstdDecompressor()


def server_msg(obj, injected=False):
    raw = (
        (oncord.INJECT_MARK + json.dumps(obj).encode())
        if injected
        else gw_server.compress(json.dumps(obj).encode(), mode=zstd.ZstdCompressor.FLUSH_BLOCK)
    )
    m = websocket.WebSocketMessage(Opcode.BINARY, False, raw, injected=injected)
    f.websocket.messages.append(m)
    oncord.websocket_message(f)
    return json.loads(dz.decompress(m.content))


gw_server = zstd.ZstdCompressor()
assert server_msg({"op": 0, "t": "HELLO_TEST", "s": 5, "d": {}})["s"] == 5
assert f.metadata["oncord_seq"] == 5 and f in oncord.GATEWAYS
assert (
    server_msg({"op": 0, "t": "MESSAGE_CREATE", "s": 5, "d": {"content": "hi"}}, injected=True)["d"]["content"] == "hi"
)
assert server_msg({"op": 0, "t": "X", "s": 6, "d": {}})["t"] == "X"
print("injection codec ok")
