# SPDX-License-Identifier: GPL-3.0-or-later
"""Removes the indentation a whole code block shares.
In messages you send or edit before Discord gets them, in everyone else's as they reach Phoenix. Tabs in
front of a line go to the next multiple of 4 columns; a block with nothing to remove keeps its tabs."""

import re
import textwrap

from oncord_api import json_body, outgoing_message, set_json_body

NAME = "Unindent"
DESCRIPTION = "Removes needless indentation from code blocks"
CATEGORY = "Chat"

FENCE = "```"
LANGUAGE = re.compile(r"[\w.+#-]*")  # what Discord takes as a language when it is alone on the first line
AT_THE_EDGE = re.compile(r"^\S", re.M)  # one such line and nothing is shared
MARGIN = re.compile(r"^[ \t]+", re.M)
NEW_POST = re.compile(r"^/channels/\d+/threads$")  # in a forum, with its first message inside
MESSAGES = re.compile(r"^/channels/\d+/messages(?:/\d+)?$")


def unindent(code):
    """The code without the indentation all its lines have."""
    if not code.strip() or AT_THE_EDGE.search(code):
        return code
    return textwrap.dedent(MARGIN.sub(lambda m: m[0].expandtabs(4), code))


def fix(content, one_line=False):
    """The message with its code blocks unindented; blocks on one line only if one_line."""
    pieces = content.split(FENCE)
    # every second piece is inside a block; the last never is, as no fence closes it
    for i in range(1, len(pieces) - 1, 2):
        first, newline, rest = pieces[i].partition("\n")
        if newline and LANGUAGE.fullmatch(first):
            pieces[i] = first + newline + unindent(rest)
        elif newline or one_line:
            pieces[i] = unindent(pieces[i])
    return FENCE.join(pieces)


def fix_message(msg):
    changed = False
    if isinstance(msg, dict):
        if isinstance(msg.get("content"), str) and "```" in msg["content"]:
            new = fix(msg["content"], one_line=True)
            if new != msg["content"]:
                msg["content"] = new
                changed = True
        changed |= fix_message(msg.get("referenced_message"))
        for snap in msg.get("message_snapshots") or []:
            if isinstance(snap, dict):
                changed |= fix_message(snap.get("message"))
    return changed


def on_request(req):
    body = message = outgoing_message(req)
    if req.method == "POST" and NEW_POST.match(req.oncord_path):
        body = json_body(req)
        message = body.get("message") if isinstance(body, dict) else None
    if isinstance(message, dict) and isinstance(message.get("content"), str) and "```" in message["content"]:
        new = fix(message["content"])
        if new != message["content"]:
            message["content"] = new
            set_json_body(req, body)


def on_response(req, data):
    if req.method != "GET" or not MESSAGES.match(req.oncord_path):
        return False
    if isinstance(data, list):
        return any([fix_message(m) for m in data])
    return fix_message(data)


def on_dispatch(event, data):
    if event in ("MESSAGE_CREATE", "MESSAGE_UPDATE"):
        return fix_message(data)
    return False
