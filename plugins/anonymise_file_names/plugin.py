# SPDX-License-Identifier: GPL-3.0-or-later
"""Renames the files you upload, keeping only their type.

Phoenix names a file twice, when it asks for an upload slot and in the message (or new forum post), and both must get
the same new name. A "SPOILER_" in front stays: it makes the file a spoiler.

The slot is asked for as soon as you add a file. native.c's button on the file chooses until you send, so the message
has the last word. It counts files with other ids than the slots' ones, but names the slot it uses.
"""

import re
import secrets
import string
import time

from oncord_api import SEND_MESSAGE, define_settings, json_body, set_json_body

NAME = "AnonymiseFileNames"
DESCRIPTION = "Gives the files you upload random names"
HOW = None
CATEGORY = "Privacy"
NATIVE = True  # the button on each file above the chat bar
PARTLY_NATIVE = True
RESTART_NEEDED = False

RANDOM, CONSISTENT, TIMESTAMP = 0, 1, 2
CHARS = string.ascii_lowercase + string.digits
MAX_LENGTH = 64
# only what looks like a file type: in "Letter to Dr. Smith" the end is part of the name
EXTENSION = re.compile(r"(?i)(?<=.)(\.tar)?\.[a-z0-9]{1,12}$")
UPLOAD_SLOTS = re.compile(r"^/channels/\d+/attachments$")
NEW_POST = re.compile(r"^/channels/\d+/threads$")  # in a forum, with its first message inside
SPOILER = "SPOILER_"

SETTINGS = define_settings(
    NAME,
    {
        "anonymiseByDefault": {
            "type": "bool",
            "label": "Rename uploads",
            "description": "Renames every file you upload",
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
_slots = {}  # an upload slot's name -> the id Phoenix gave the file
_chosen = {}  # that id -> what its button was set to: a new name or not


def random_stem():
    length = min(max(int(SETTINGS.store.randomisedLength), 1), MAX_LENGTH)
    return "".join(secrets.choice(CHARS) for _ in range(length))


STEMS = {
    RANDOM: random_stem,
    CONSISTENT: lambda: SETTINGS.store.consistent,
    TIMESTAMP: lambda: str(time.time_ns() // 1_000_000),
}


def new_name(name):
    """Nothing of the old name stays but its extension."""
    kept = EXTENSION.search(name)
    return STEMS[SETTINGS.store.method]() + (kept[0] if kept else "")


def anon(name):
    if name not in _names:
        spoiler = name.startswith(SPOILER)
        _names[name] = (SPOILER if spoiler else "") + new_name(name[len(SPOILER) :] if spoiler else name)
        if len(_names) > 500:
            _names.pop(next(iter(_names)))
    return _names[name]


def wanted(attachment, done):
    """Does this file get a new name? Its button decides, and the setting for the files it wasn't used on."""
    fid = _slots.get(attachment.get("uploaded_filename")) if done else None
    return _chosen.get(fid, SETTINGS.store.anonymiseByDefault)


def rename(items, done=False):
    """done: this is the message itself, so forget the names; the same file uploaded again gets a new one."""
    changed = False
    used = []
    for a in items or []:
        if not isinstance(a, dict) or not isinstance(a.get("filename"), str) or not wanted(a, done):
            continue
        if a["filename"] not in _names.values():
            old = a["filename"]
            a["filename"] = anon(old)
            changed = True
            if done:
                used.append(old)
    for old in used:
        _names.pop(old, None)
    return changed


def on_request(req):
    if req.method != "POST" or not (SETTINGS.store.anonymiseByDefault or True in _chosen.values()):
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


def on_response(req, data):
    """Which file each slot is for."""
    if req.method != "POST" or not UPLOAD_SLOTS.match(req.oncord_path) or not isinstance(data, dict):
        return
    for slot in data.get("attachments") or []:
        if isinstance(slot, dict) and isinstance(slot.get("upload_filename"), str):
            _slots[slot["upload_filename"]] = str(slot.get("id"))
            if len(_slots) > 500:
                _slots.pop(next(iter(_slots)))


def on_command(args):
    """A click on a file's button: "rename 3" or "keep 3". "start": a new Phoenix, which counts from 1 again."""
    what, _, fid = args.partition(" ")
    if what == "start":
        _chosen.clear()
    elif what in ("rename", "keep") and fid.isdigit():
        _chosen[fid] = what == "rename"
