# SPDX-License-Identifier: GPL-3.0-or-later
"""Gateway events held back by later() from on_dispatch: the channel's later events wait behind them, other
channels don't, and everything goes out once and in order."""

import asyncio
import json
import pathlib
import sys
import threading
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from compression import zstd
from helpers import PATH, FakeApi
from mitmproxy import websocket
from mitmproxy.test import tflow
from wsproto.frame_protocol import Opcode

from parity_common import P, oncord, turn_on

import injector


class Gateway:
    """One connection: put() is Discord sending, got is what Phoenix read."""

    def __init__(self):
        self.flow = tflow.twebsocketflow()
        self.flow.metadata["oncord_gw"] = oncord.GatewayStream("zstd-stream")
        self.discord, self.phoenix = zstd.ZstdCompressor(), zstd.ZstdDecompressor()
        self.seq, self.got = 0, []

    def put(self, event, data):
        self.seq += 1
        text = json.dumps({"op": 0, "t": event, "s": self.seq, "d": data}).encode()
        self._pass(self.discord.compress(text, mode=zstd.ZstdCompressor.FLUSH_BLOCK), False)

    def inject(self, flow, to_phoenix, raw, is_text):
        """Like mitmproxy: an injected message comes by a bit later, as a task."""
        if flow is self.flow:
            asyncio.get_running_loop().call_soon(self._pass, raw, True)

    def _pass(self, raw, injected):
        m = websocket.WebSocketMessage(Opcode.BINARY, False, raw, injected=injected)
        self.flow.websocket.messages.append(m)
        oncord.websocket_message(self.flow)
        if not m.dropped:
            self.got.append(json.loads(self.phoenix.decompress(m.content)))

    def ids(self):
        return [e["d"].get("id") or e["t"] for e in self.got]


def message(mid, cid="5", **more):
    return {
        "id": mid,
        "channel_id": cid,
        "guild_id": "9",
        "content": "x",
        "author": {"id": "8", "username": "b"},
        **more,
    }


def reply(mid, ref):
    return message(mid, type=19, message_reference={"channel_id": "5", "message_id": ref})


def run(scene):
    kept, v = injector.inject, P["ValidReply"]
    turn_on("ValidReply")
    v.lookups._asked.clear()

    async def main():
        gate, gw = threading.Event(), Gateway()

        def original(*_):
            gate.wait(5)
            return 200, [message("80")]

        v.cache.clear()
        v.api = FakeApi({"/channels/5/messages?limit=1&around=80": original}, [], record=PATH)
        injector.inject = gw.inject
        injector.GATEWAYS.clear()
        try:
            await scene(gw, gate)
        finally:
            gate.set()
            injector.inject = kept
            injector.GATEWAYS.clear()

    asyncio.run(main())


async def until(ready, seconds=3):
    end = time.monotonic() + seconds
    while not ready():
        assert time.monotonic() < end
        await asyncio.sleep(0.01)


def test_order_is_kept():
    async def scene(gw, gate):
        gw.put("MESSAGE_CREATE", message("90"))
        start = time.monotonic()
        gw.put("MESSAGE_CREATE", reply("91", "80"))
        assert time.monotonic() - start < 0.1  # the proxy goes on
        gw.put("MESSAGE_CREATE", message("92"))
        gw.put("MESSAGE_CREATE", message("60", "6"))  # another channel: at once
        injector.send_event("MESSAGE_UPDATE", message("93"))  # a plugin's: behind it as well
        await asyncio.sleep(0.1)
        assert gw.ids() == ["90", "60"], gw.ids()
        gate.set()
        await until(lambda: len(gw.got) >= 3)
        gw.put("MESSAGE_CREATE", message("94"))  # comes while the queue is going out: still last
        await until(lambda: len(gw.got) == 6)
        assert gw.ids() == ["90", "60", "91", "92", "93", "94"], gw.ids()
        assert gw.got[2]["d"]["referenced_message"]["id"] == "80"
        seqs = [e["s"] for e in gw.got]
        assert seqs == sorted(seqs), seqs  # Phoenix resumes from the last one it saw
        assert not gw.flow.metadata["oncord_held"]
        gw.put("MESSAGE_CREATE", message("95"))
        assert gw.ids()[-1] == "95"

    run(scene)


def test_never_waits_long():
    async def scene(gw, gate):  # the original never comes
        gw.put("MESSAGE_CREATE", reply("91", "80"))
        start = time.monotonic()
        await until(lambda: gw.got)
        assert 0.8 < time.monotonic() - start < 1.4 and "referenced_message" not in gw.got[0]["d"]
        await asyncio.sleep(0.05)
        assert gw.ids() == ["91"]

    run(scene)


def test_a_stuck_or_broken_plugin():
    async def scene(gw, gate):
        kept, injector.HELD_LIMIT = injector.HELD_LIMIT, 0.2
        try:
            injector.GATEWAYS.add(gw.flow)
            stuck = {"op": 0, "t": "MESSAGE_CREATE", "s": 1, "d": message("70")}
            broken = {"op": 0, "t": "MESSAGE_CREATE", "s": 2, "d": message("71")}
            assert injector.hold_event(gw.flow, stuck, [lambda: gate.wait(5)])
            assert injector.hold_event(gw.flow, broken, [lambda: 1 / 0])
            await until(lambda: len(gw.got) == 2, 1)
            assert gw.ids() == ["70", "71"]
            gate.set()
            await asyncio.sleep(0.05)
            assert gw.ids() == ["70", "71"]  # once, also when the work ends after all
        finally:
            injector.HELD_LIMIT = kept

    run(scene)


if __name__ == "__main__":
    test_order_is_kept()
    test_never_waits_long()
    test_a_stuck_or_broken_plugin()
    print("held events ok")
