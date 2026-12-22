# SPDX-License-Identifier: GPL-3.0-or-later

import re
import secrets
import string
import time

from oncord_api import SEND_MESSAGE, define_settings, json_body, set_json_body

NAME = "AnonymiseFileNames"
DESCRIPTION = "Gives the files you upload random names"
CATEGORY = "Privacy"
ENABLED_BY_DEFAULT = False

RANDOM, CONSISTENT, TIMESTAMP = 0, 1, 2
CHARS = string.ascii_lowercase + string.digits
MAX_LENGTH = 64
EXTENSION = re.compile(r"(?i)(?<=.)(\.tar)?\.[a-z0-9]{1,12}$")
UPLOAD_SLOTS = re.compile(r"^/channels/\d+/attachments$")
NEW_POST = re.compile(r"^/channels/\d+/threads$")  # in a forum, with its first message inside
SPOILER = "SPOILER_"

SETTINGS = define_settings(
    NAME,
    {
        "anonymiseByDefault": {
            "type": "bool",
            "label": "Anonymise by default",
            "description": "Renames every upload unless you say otherwise",
            "default": True,
        },
        "method": {
            "type": "select",
            "label": "Method",
            "description": "How the new name is made",
            "default": RANDOM,
            "options": [(RANDOM, "Random Characters"), (CONSISTENT, "Consistent"), (TIMESTAMP, "Timestamp")],
        },
        "randomisedLength": {
            "type": "number",
            "label": "Random length",
            "description": "How many random characters the new name has",
            "default": 7,
        },
        "consistent": {
            "type": "string",
            "label": "Fixed name",
            "description": "The name every file gets with the Consistent method",
            "default": "image",
        },
    },
)

_names = {}  # original name -> new name, so the slot and the message agree


def random_stem():
    try:
        length = int(SETTINGS.store.randomisedLength)
    except (TypeError, ValueError):
        length = SETTINGS.defs["randomisedLength"]["default"]
    return "".join(secrets.choice(CHARS) for _ in range(min(max(length, 1), MAX_LENGTH)))


STEMS = {
    RANDOM: random_stem,
    CONSISTENT: lambda: str(SETTINGS.store.consistent),
    TIMESTAMP: lambda: str(time.time_ns() // 1_000_000),
}


def new_name(name):
    kept = EXTENSION.search(name)
    return STEMS.get(SETTINGS.store.method, random_stem)() + (kept[0] if kept else "")


def anon(name):
    if name not in _names:
        spoiler = name.startswith(SPOILER)
        _names[name] = (SPOILER if spoiler else "") + new_name(name[len(SPOILER) :] if spoiler else name)
        if len(_names) > 500:
            _names.pop(next(iter(_names)))
    return _names[name]


def rename(items, done=False):
    """done: this is the message itself, so forget the names; the same file
    uploaded again gets a new one."""
    changed = False
    used = []
    for a in items or []:
        if isinstance(a, dict) and isinstance(a.get("filename"), str) and a["filename"] not in _names.values():
            old = a["filename"]
            a["filename"] = anon(old)
            changed = True
            if done:
                used.append(old)
    for old in used:
        _names.pop(old, None)
    return changed


def on_request(req):
    if req.method != "POST" or not SETTINGS.store.anonymiseByDefault:
        return
    if UPLOAD_SLOTS.match(req.oncord_path):
        body = json_body(req)
        if isinstance(body, dict) and rename(body.get("files")):
            set_json_body(req, body)
    elif SEND_MESSAGE.match(req.oncord_path):
        body = json_body(req)
        if isinstance(body, dict) and rename(body.get("attachments"), done=True):
            set_json_body(req, body)
    elif NEW_POST.match(req.oncord_path):
        body = json_body(req)
        message = body.get("message") if isinstance(body, dict) else None
        if isinstance(message, dict) and rename(message.get("attachments"), done=True):
            set_json_body(req, body)
