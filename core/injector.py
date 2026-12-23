# SPDX-License-Identifier: GPL-3.0-or-later

import asyncio
import json

from mitmproxy import ctx

import local_only
from logs import log

GATEWAYS = set()  # flows of the open gateway connections
INJECT_MARK = b"\x00oncord-inject\x00"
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
    """mitmproxy's event loop, from any thread. LOOP is only set after the first websocket
    message."""
    if LOOP is not None:
        return LOOP
    try:
        return ctx.master.event_loop
    except AttributeError:  # mitmproxy hasn't started yet
        return None


def on_loop(fn, *args):
    loop = mitm_loop()
    if loop is not None and running_loop() is not loop:
        loop.call_soon_threadsafe(fn, *args)
    else:
        fn(*args)


def inject(flow, to_phoenix, raw, is_text):
    ctx.master.commands.call("inject.websocket", flow, to_phoenix, raw, is_text)


def send_event(event, data):
    on_loop(_send_event, event, data)


def _send_event(event, data):
    if event == "MESSAGE_CREATE":
        local_only.ours(data.get("id"))  # Discord must not hear about this message
    for flow in list(GATEWAYS):
        payload = {"op": 0, "t": event, "s": flow.metadata.get("oncord_seq"), "d": data}
        raw = INJECT_MARK + compact(payload)
        try:
            inject(flow, True, raw, False)
        except Exception:
            log.exception("could not send %s to Phoenix", event)
