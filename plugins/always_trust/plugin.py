# SPDX-License-Identifier: GPL-3.0-or-later
"""Skips Discord's questions about web links and risky downloads.
Phoenix reads native-always-trust.txt ("@domain<TAB>1", "@file<TAB>1") when it starts."""

import chat_rows
from oncord_api import define_settings

NAME = "AlwaysTrust"
DESCRIPTION = "Opens web links without asking if you're sure"
CATEGORY = "Utility"
NATIVE = True
RESTART_NEEDED = True

FILE = chat_rows.ChatFile("always-trust")


def _write(_value=None):
    for key in ("domain", "file"):
        FILE.option(key, "1" if getattr(SETTINGS.store, key) else "0")
    FILE.write()


SETTINGS = define_settings(
    NAME,
    {
        "domain": {
            "type": "bool",
            "label": "Web links",
            "description": "Opens web links right away, except to sites Discord blocks",
            "default": True,
            "on_change": _write,
        },
        "file": {
            "type": "bool",
            "label": "Downloads",
            "description": "Opens links to possibly harmful files right away",
            "default": False,
            "on_change": _write,
        },
    },
)


FILE.write_when_ready(_write)
