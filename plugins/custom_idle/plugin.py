# SPDX-License-Identifier: GPL-3.0-or-later

import threading
import time

from oncord_api import config, define_settings, notify, presence_of, resend_presence, save_config

NAME = "CustomIdle"
DESCRIPTION = "Changes how long you can be away before you show as idle"
SETUP = "set the minutes in its settings"
CATEGORY = "Utility"
ENABLED_BY_DEFAULT = False
PHOENIX_IDLE_MINUTES = 10  # Discord's own idle time
BACK_ONLINE_MESSAGE = (
    "You're back, but others still see you as idle. To go online, turn off Stay idle in Custom Idle's settings."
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
_idle = {}


def _migrate():
    """The old `minutes` setting counted from Phoenix's own idle; 0 was never."""
    cfg = config(NAME)
    if "minutes" in cfg:
        m = cfg.pop("minutes")
        if "idleTimeout" not in cfg:
            cfg["idleTimeout"] = int(m) + PHOENIX_IDLE_MINUTES if m else 0
        save_config(NAME, cfg)


def auto_idle(p):
    return p.get("status") == "idle" and (p.get("afk") is True or bool(p.get("since")))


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
    global _allow_idle, _held
    _stop_timer()
    _allow_idle = False
    _held = False


def exit_idle():
    if not _held:
        return False
    _reset()
    resend_presence()
    return True


def on_send(op, d):
    global _last_status, _timer, _allow_idle, _held
    p = presence_of(op, d)
    if not p:
        return False
    if op == 2:  # a new connection ends being kept idle
        _reset()
    _migrate()
    if auto_idle(p):
        _held = False
        if _allow_idle:
            _idle.update(status="idle", since=p.get("since") or int(time.time() * 1000), afk=p.get("afk", True))
            return False
        minutes = SETTINGS.store.idleTimeout or 0
        if minutes > 0:
            delay = minutes - PHOENIX_IDLE_MINUTES
            if delay <= 0:
                _allow_idle = True
                _idle.update(status="idle", since=p.get("since") or int(time.time() * 1000), afk=p.get("afk", True))
                return False
            if _timer is None:
                _timer = threading.Timer(delay * 60, _let_idle)
                _timer.daemon = True
                _timer.start()
        p["status"] = _last_status
        p["afk"] = False
        p["since"] = 0
        return True
    # not idle from being away: you're back, or you picked a status
    if _allow_idle and SETTINGS.store.remainInIdle and p.get("status") == _last_status:
        if not _held:
            _held = True
            notify(BACK_ONLINE_MESSAGE)
        p["status"] = "idle"
        p["since"] = _idle.get("since") or int(time.time() * 1000)
        p["afk"] = _idle.get("afk", True)
        return True
    if p.get("status") in ("online", "dnd", "idle", "invisible"):
        _last_status = p["status"]
    _reset()
    return False


def on_command(args):
    word = args.strip().lower()
    if word == "never":
        SETTINGS.set("idleTimeout", 0)
        return "You won't go idle on your own."
    if word.isdigit() and int(word) > 0:
        SETTINGS.set("idleTimeout", int(word))
        return f"You'll go idle after {word} minutes."
    if word in ("back", "online", "exit"):
        if not _allow_idle:
            return "You're not being kept idle."
        _reset()
        resend_presence()
        return "Welcome back, you're online again."
    return None
