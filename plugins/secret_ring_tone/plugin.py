# SPDX-License-Identifier: GPL-3.0-or-later
"""Rings with one of Discord's rare secret ringtones on every call.
native.c patches Phoenix's ringtone picker once, at start; holiday ringtones stay. It reads the setting
from native-secret-ring-tone.txt ("@onlySnow<TAB>1")."""

import chat_rows
from oncord_api import define_settings

NAME = "SecretRingToneEnabler"
DESCRIPTION = "Rings with Discord's rare secret ringtone on every call"
LABEL = "Secret Ringtone"
CATEGORY = "Voice"
NATIVE = True
RESTART_NEEDED = True

FILE = chat_rows.ChatFile("secret-ring-tone")


def _write(value=None):
    FILE.option("onlySnow", "1" if (SETTINGS.store.onlySnow if value is None else value) else "0")
    FILE.write()


SETTINGS = define_settings(
    NAME,
    {
        "onlySnow": {
            "type": "bool",
            "label": "Only Snow Halation",
            "description": "Plays only the Snow Halation ringtone and never the other one",
            "default": False,
            "on_change": _write,
        },
    },
)


FILE.write_when_ready(_write)
