# SPDX-License-Identifier: GPL-3.0-or-later

import time

import chat_rows
from oncord_api import define_settings, my_id

NAME = "CallTimer"
DESCRIPTION = "Shows how long you've been in the current call"
CATEGORY = "Voice"
ENABLED_BY_DEFAULT = False
NATIVE = True
RESTART_NEEDED = False

FILE = chat_rows.ChatFile("call-timer")
state = {"session": None, "channel": None, "since": None}


def _write(_value=None):
    FILE.option("since", state["since"] or "")
    FILE.option("format", SETTINGS.store.format)
    FILE.write()


SETTINGS = define_settings(
    NAME,
    {
        "format": {
            "type": "select",
            "label": "Format",
            "description": "How the time is written",
            "options": [("stopwatch", "Stopwatch: 1d 02:03:04"), ("human", "Words: 1d 2h 3m 4s")],
            "default": "stopwatch",
            "on_change": _write,
        },
    },
)


def format_duration(ms, human=False):
    days, rest = divmod(int(ms), 86_400_000)
    hours, rest = divmod(rest, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    seconds = rest // 1000
    day = f"{days}d " if days else ""
    if human:
        if days or hours:
            return f"{day}{hours}h {minutes}m {seconds}s"
        return f"{minutes}m {seconds}s" if minutes else f"{seconds}s"
    if days or hours:
        return f"{day}{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


def joined(channel, now_ms=None):
    if not channel:
        changed = state["channel"] is not None
        state.update(channel=None, since=None)
    elif channel != state["channel"]:
        changed = True
        state.update(channel=channel, since=int(now_ms if now_ms is not None else time.time() * 1000))
    else:
        changed = False
    if changed:
        _write()
    return changed


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event == "READY":
        state["session"] = data.get("session_id")
        joined(None)  # a new session is in no call yet
    elif event == "VOICE_STATE_UPDATE":
        me = my_id()
        if (
            me
            and str(data.get("user_id")) == str(me)
            and (not state["session"] or data.get("session_id") == state["session"])
        ):
            joined(data.get("channel_id"))
    return False


def on_command(args):
    if not state["since"]:
        return "You're not in a voice call (as far as oncord has seen)."
    ms = int(time.time() * 1000) - state["since"]
    return "In voice for " + format_duration(max(0, ms), SETTINGS.store.format == "human")
