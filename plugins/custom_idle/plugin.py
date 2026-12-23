# SPDX-License-Identifier: GPL-3.0-or-later
"""Changes how long you can be away before you show as idle.

Phoenix sends "idle" after PHOENIX_IDLE_MINUTES and on_send holds it back until idleTimeout, so going idle sooner
isn't possible. An idle you picked yourself isn't touched, and neither is "afk": Discord uses that to send
notifications to your phone.
"""

import threading
import time

from oncord_api import (
    config,
    define_settings,
    menu_update,
    my_id,
    notify,
    presence_of,
    resend_presence,
    save_config,
    user_menu,
)

NAME = "CustomIdle"
DESCRIPTION = "Changes when you show as idle, and can keep you idle after you come back"
SETUP = "set the minutes in its settings"
CATEGORY = "Utility"
PHOENIX_IDLE_MINUTES = 10  # Discord's own idle time
BACK_ONLINE_MESSAGE = (
    "You're back, but others still see you as idle. To go online, right-click yourself in a member list: Exit Idle."
)

SETTINGS = define_settings(
    NAME,
    {
        "idleTimeout": {
            "type": "number",
            "label": "Idle timeout",
            "description": "Minutes until you show as idle, 10 or more, or 0 for never",
            "default": 10,
        },
        "remainInIdle": {
            "type": "bool",
            "label": "Stay idle",
            "description": "Keeps you idle after you come back, until you change it yourself",
            "default": True,
            "on_change": lambda on: None if on else exit_idle(),
        },
    },
)

_last_status = "online"  # your status before Phoenix made you idle
_timer = None
_allow_idle = False  # the timeout ran out: idle goes through
_held = False  # you came back, but remainInIdle keeps you idle
_since = 0  # when you left, from the idle presence we let through


def _migrate():
    """The old `minutes` setting counted from Phoenix's own idle; 0 was never."""
    cfg = config(NAME)
    if "minutes" in cfg:
        m = cfg.pop("minutes")
        if "idleTimeout" not in cfg:
            cfg["idleTimeout"] = int(m) + PHOENIX_IDLE_MINUTES if m else 0
        save_config(NAME, cfg)


def auto_idle(p):
    """Idle because you left, not because you picked it."""
    return p.get("status") == "idle" and _last_status != "idle" and (p.get("afk") is True or bool(p.get("since")))


def _hold(on):
    """Start or stop keeping you idle. Exit Idle shows in your menu meanwhile."""
    global _held
    if on != _held:
        _held = on
        menu_update("user", my_id())


def _let_idle():
    global _allow_idle, _timer
    _allow_idle = True
    _timer = None
    resend_presence()


def _stop_timer():
    global _timer
    if _timer:
        _timer.cancel()
        _timer = None


def _reset():
    global _allow_idle
    _stop_timer()
    _allow_idle = False
    _hold(False)


def exit_idle():
    if _held:
        _reset()
        resend_presence()


def on_switch(_on):
    _reset()


def menu_exit(_user_id, _guild_id):
    exit_idle()
    return "You'll show as online again in a moment."


user_menu(NAME, "exit", "Exit Idle", menu_exit, when=lambda user_id: _held and user_id == my_id())


def on_send(op, d):
    global _last_status, _timer, _allow_idle, _since
    p = presence_of(op, d)
    if not p:
        return False
    if op == 2:  # a new connection ends being kept idle
        _reset()
    _migrate()
    if auto_idle(p):
        _hold(False)
        minutes = SETTINGS.store.idleTimeout
        delay = minutes - PHOENIX_IDLE_MINUTES
        if minutes > 0 and delay <= 0:
            _allow_idle = True
        if _allow_idle:
            _since = p.get("since") or int(time.time() * 1000)
            return False
        if minutes > 0 and _timer is None:
            _timer = threading.Timer(delay * 60, _let_idle)
            _timer.daemon = True
            _timer.start()
        p["status"] = _last_status
        p["since"] = 0
        return True
    # not idle from being away: you're back, or you picked a status
    if _allow_idle and SETTINGS.store.remainInIdle and p.get("status") == _last_status:
        if not _held:
            _hold(True)
            notify(BACK_ONLINE_MESSAGE)
        p["status"] = "idle"
        p["since"] = _since
        return True
    if p.get("status") in ("online", "dnd", "idle", "invisible"):
        _last_status = p["status"]
    _reset()
    return False
