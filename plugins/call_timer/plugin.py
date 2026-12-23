# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows how long you've been in a call, in the panel at the bottom left.
Only the voice state of this Phoenix's own session (named in READY) counts, not of your other devices."""

import time

import chat_rows
from oncord_api import define_settings, my_id

NAME = "CallTimer"
DESCRIPTION = "Shows how long you've been in the current call"
CATEGORY = "Voice"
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


def joined(channel):
    if channel != state["channel"]:
        state.update(channel=channel, since=int(time.time() * 1000) if channel else None)
        _write()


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
