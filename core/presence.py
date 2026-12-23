# SPDX-License-Identifier: GPL-3.0-or-later
"""Your presence: what Phoenix sends to Discord, and how plugins change it."""

import json
import threading
import time

import injector
import plugin_loader
from logs import log
from oncord_api import DROP

LAST_PRESENCE = {}  # the last one Phoenix sent, before plugins changed it

# Seconds between presence updates (op 3), counting Phoenix's own. Earlier resends become one, sent when the
# time is up; the same presence is never sent twice in a row.
PRESENCE_GAP = 15.0
_presence = {"sent": None, "at": -1e9, "timer": None}


def _copy(d):
    return json.loads(json.dumps(d))


def apply_send(op, d):
    """Let plugins edit a message Phoenix sends. True if one did, DROP if it mustn't go out."""
    changed = False
    for p in plugin_loader.active().with_hook("on_send"):
        result = plugin_loader.call(p, "on_send", op, d)
        if result is DROP:
            return DROP
        if result:
            changed = True
    return changed


def from_phoenix(d):
    """Remember the presence Phoenix wants, before plugins change it."""
    LAST_PRESENCE.clear()
    LAST_PRESENCE.update(_copy(d))


def sent(d):
    """Remember the presence that went to Discord, from Phoenix or from us."""
    _presence["sent"] = _copy(d)
    _presence["at"] = time.monotonic()


def resend_presence():
    """Send your presence through the plugins again, so a changed setting applies now. Safe from any
    thread."""
    injector.on_loop(_resend_presence)


def _resend_presence():
    if not LAST_PRESENCE or not injector.GATEWAYS:
        return
    d = _copy(LAST_PRESENCE)
    apply_send(3, d)
    if d == _presence["sent"]:
        return  # Discord already has it
    wait = _presence["at"] + PRESENCE_GAP - time.monotonic()
    if wait > 0:
        _resend_in(wait)
        return
    raw = injector.compact({"op": 3, "d": d})
    went = False
    for flow in list(injector.GATEWAYS):
        try:
            injector.inject(flow, False, raw, True)
            went = True
        except Exception:
            log.exception("could not resend presence")
    if went:
        sent(d)


def _resend_in(seconds):
    if _presence["timer"] is None:
        t = threading.Timer(seconds, _timer_done)
        t.daemon = True
        _presence["timer"] = t
        t.start()


def _timer_done():
    _presence["timer"] = None
    resend_presence()
