# SPDX-License-Identifier: GPL-3.0-or-later
"""Tells native.c how loud Discord's own sounds may be.
native-notification-volume.txt has "@volume<TAB>40"; native.c looks at it twice a second at most."""

import chat_rows
from oncord_api import define_settings

NAME = "NotificationVolume"
DESCRIPTION = "Sets the volume of Discord's own sounds"
SETUP = "set the volume in its settings"
CATEGORY = "Utility"
NATIVE = True
RESTART_NEEDED = False

FILE = chat_rows.ChatFile("notification-volume")


def percent(value):
    """The setting as the whole percentage the C side reads: 0..100."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return 100
    if v != v:  # NaN
        return 100
    return int(round(min(100.0, max(0.0, v))))


def _write(value=None):
    FILE.option("volume", percent(SETTINGS.store.notificationVolume if value is None else value))
    FILE.write()


SETTINGS = define_settings(
    NAME,
    {
        "notificationVolume": {
            "type": "number",
            "label": "Volume",
            "description": "How loud Discord's own sounds are, from 0 to 100",
            "default": 100,
            "on_change": _write,
        },
    },
)


FILE.write_when_ready(_write)
