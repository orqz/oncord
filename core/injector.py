# SPDX-License-Identifier: GPL-3.0-or-later
"""The open gateway connections, sending our own messages through them, and events held for a plugin's
later()."""

import asyncio
import collections
import json
import threading

from mitmproxy import ctx

import local_only
from logs import log

GATEWAYS = set()  # flows of the open gateway connections
INJECT_MARK = b"\x00oncord-inject\x00"
HELD_MARK = b"\x00oncord-held\x00"  # then the channel id: its next held event's turn
HELD_LIMIT = 2.0  # seconds an event waits at most
LOOP = None  # mitmproxy's event loop; injecting must happen on it


def compact(payload):
    """JSON bytes without spaces, as Discord and Phoenix write it."""
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode()


def running_loop():
    try:
        return asyncio.get_running_loop()
    except RuntimeError:
        return None


def remember_loop():
    global LOOP
    if LOOP is None:
        LOOP = running_loop()


def mitm_loop():
    """mitmproxy's event loop, from any thread. LOOP is only set after the first websocket message."""
    if LOOP is not None:
        return LOOP
    try:
        return ctx.master.event_loop
    except AttributeError:  # mitmproxy hasn't started yet
        return None


def on_loop(fn, *args):
    """Run fn on mitmproxy's event loop, or right away if already on it or there is none."""
    loop = mitm_loop()
    if loop is not None and running_loop() is not loop:
        loop.call_soon_threadsafe(fn, *args)
    else:
        fn(*args)


def inject(flow, to_phoenix, raw, is_text):
    ctx.master.commands.call("inject.websocket", flow, to_phoenix, raw, is_text)


def send_event(event, data):
    """Send Phoenix a gateway event as if it came from Discord. Safe from any thread.

    It must be compressed in order with the real messages, so it is injected as marked plain JSON, and
    websocket_message() in gateway.py compresses it when its turn comes.
    """
    on_loop(_send_event, event, data)


def _send_event(event, data):
    if event == "MESSAGE_CREATE":
        local_only.ours(data.get("id"))  # Discord must not hear about this message
    for flow in list(GATEWAYS):
        payload = {"op": 0, "t": event, "s": flow.metadata.get("oncord_seq"), "d": data}
        if wait_behind(flow, payload):
            continue
        raw = INJECT_MARK + compact(payload)
        try:
            inject(flow, True, raw, False)
        except Exception:
            log.exception("could not send %s to Phoenix", event)


# Held events. flow.metadata["oncord_held"]: channel id -> its waiting events, oldest first. A queue stays
# until its last event is in the stream, so nothing overtakes it.


class _Held:
    def __init__(self, payload, ready):
        self.raw = compact(payload)
        self.ready = ready


def _channel(payload):
    d = payload.get("d")
    return str(d["channel_id"]) if isinstance(d, dict) and d.get("channel_id") else None


def hold_event(flow, payload, works):
    """Keep an event back while works change its data in a thread. False if there is no loop to wait on
    (tests): the works have run then."""
    cid, loop = _channel(payload), running_loop()

    def run():
        for work in works:
            try:
                work()
            except Exception:
                log.exception("a plugin crashed finishing %s", payload.get("t"))

    if loop is None or cid is None:
        if loop is None:
            run()
        return False
    held = _Held(payload, False)  # as it is now, for when the works take too long
    flow.metadata.setdefault("oncord_held", {}).setdefault(cid, collections.deque()).append(held)

    def done(finished):  # on the loop
        if held.ready:
            return
        if finished:
            held.raw = compact(payload)
        held.ready = True
        _next_held(flow, cid, held)

    def work_then_tell():
        run()
        loop.call_soon_threadsafe(done, True)

    threading.Thread(target=work_then_tell, daemon=True, name="oncord-held-event").start()
    loop.call_later(HELD_LIMIT, done, False)
    return True


def wait_behind(flow, payload):
    """If an earlier event of the same channel is held, queue this one after it. True if so."""
    queue = flow.metadata.get("oncord_held", {}).get(_channel(payload))
    if not queue:
        return False
    queue.append(_Held(payload, True))
    return True


def _next_held(flow, cid, held):
    """Ask for held's turn in the stream, if it's the first of its channel."""
    queue = flow.metadata.get("oncord_held", {}).get(cid)
    if queue and queue[0] is held:
        try:
            inject(flow, True, HELD_MARK + cid.encode(), False)
        except Exception:
            log.exception("could not send a held event to Phoenix")


def take_held(flow, content):
    """The event whose turn it is, for the HELD_MARK message content."""
    cid = content[len(HELD_MARK) :].decode()
    queues = flow.metadata["oncord_held"]
    payload = json.loads(queues[cid].popleft().raw)
    if not queues[cid]:
        del queues[cid]
    elif queues[cid][0].ready:
        _next_held(flow, cid, queues[cid][0])
    payload["s"] = flow.metadata.get("oncord_seq")  # Phoenix has seen newer ones by now
    return compact(payload)
