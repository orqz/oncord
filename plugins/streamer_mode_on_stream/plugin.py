# SPDX-License-Identifier: GPL-3.0-or-later
"""Switches Discord's Streamer Mode on while you stream, and off again if it was off before."""

import threading

import chat_rows
from oncord_api import config, my_id, save_config

NAME = "StreamerModeOnStream"
DESCRIPTION = "Hides your private details with Streamer Mode while you share your screen"
HOW = "Discord's Appearance settings say what Streamer Mode hides"
CATEGORY = "Privacy"
NATIVE = True
RESTART_NEEDED = False

SIGNED_IN = 5  # seconds from READY until Phoenix knows the account, whose switch it is

FILE = chat_rows.ChatFile("streamer-mode")
streams = set()  # the keys of your own streams


def write(signed_in=True):
    FILE.option("live", int(bool(streams)) if signed_in else "")
    FILE.option("ours", int(bool(config(NAME).get("ours"))))
    FILE.write()


EVENTS = ("READY", "STREAM_CREATE", "STREAM_DELETE")


def on_dispatch(event, data):
    if event == "READY":  # what ran before is over, also if Discord was closed while you streamed
        streams.clear()
        write(signed_in=False)
        timer = threading.Timer(SIGNED_IN, write)
        timer.daemon = True
        timer.start()
    elif event in ("STREAM_CREATE", "STREAM_DELETE") and isinstance(data, dict):
        key = str(data.get("stream_key") or "")  # it ends with who streams
        if my_id() and key.split(":")[-1] == str(my_id()):
            (streams.add if event == "STREAM_CREATE" else streams.discard)(key)
            write()
    return False


def on_command(args):
    """Whether native.c was the one who switched the mode on."""
    if args in ("ours 0", "ours 1"):
        save_config(NAME, {**config(NAME), "ours": args == "ours 1"})
        write()


def on_switch(on):
    if not on and config(NAME).get("ours"):  # the mode stays as it is, and is yours to switch
        save_config(NAME, {**config(NAME), "ours": False})


write(signed_in=False)  # not what an earlier run left in the file
