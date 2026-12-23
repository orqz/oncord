# SPDX-License-Identifier: GPL-3.0-or-later
"""Adds "Mention" to a message's menu, to start a mention of its author.
native.c types the text of native-quick-mention.txt into the message box on Phoenix's next mouse or key
event. Nothing is sent."""

import itertools
import time

import chat_rows
from files import write_atomic
from oncord_api import message_menu, notify

NAME = "QuickMention"
DESCRIPTION = "Starts a mention of a message's author"
CATEGORY = "Chat"
HOW = "Right-click a message, then oncord"
NATIVE = True
RESTART_NEEDED = False

FILE = chat_rows.DIR / "native-quick-mention.txt"
_seq = itertools.count(int(time.time() * 1000))


def request_line(author, seq, now):
    """What the native half reads: number, unix seconds, the text."""
    return f"{seq}\t{int(now)}\t<@{int(author)}> \n"


def on_response(req, data):
    chat_rows.MODEL.on_response(req, data)
    return False


def on_dispatch(event, data):
    chat_rows.MODEL.on_dispatch(event, data)
    return False


def mention(channel_id, message_id):
    m = chat_rows.MODEL.get(message_id)
    if not m or not str(m.author or "").isdigit():
        notify("QuickMention: oncord hasn't seen who wrote that message (open the channel again).")
        return
    write_atomic(FILE, request_line(m.author, next(_seq), time.time()))


message_menu(NAME, "mention", "Mention", mention, icon="At")
