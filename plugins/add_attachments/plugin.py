# SPDX-License-Identifier: GPL-3.0-or-later

import threading
from pathlib import Path

import uploads
from oncord_api import IS_VOICE_MESSAGE, my_id, notify, user_action

NAME = "AddAttachments"
DESCRIPTION = "Adds more files to a message you already sent"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
WAITING = True
RESTART_NEEDED = False

MAX_FILES = 10
PLAIN_TYPES = (0, 19)


def _run(fn):
    threading.Thread(target=user_action(fn), daemon=True, name="oncord-addattach").start()


def get_message(cid, mid):
    status, data = uploads.api("GET", f"/channels/{cid}/messages?limit=1&around={mid}")
    if status != 200 or not isinstance(data, list):
        return None
    return next((m for m in data if isinstance(m, dict) and m.get("id") == mid), None)


def problem(msg, count):
    if not msg:
        return "Couldn't find that message."
    if str((msg.get("author") or {}).get("id")) != str(my_id()):
        return "Someone else sent that message, so you can't change its files."
    if (msg.get("flags") or 0) & IS_VOICE_MESSAGE:
        return "A voice message can't hold other files."
    if msg.get("type") not in PLAIN_TYPES:
        return "Discord doesn't let that kind of message hold files."
    free = MAX_FILES - len(msg.get("attachments") or [])
    if free <= 0:
        return "That message already holds as many files as Discord allows."
    if count > free:
        return f"You chose {count} files, but the message can only take {free} more."
    return None


def add(cid, mid, paths):
    wrong = problem(get_message(cid, mid), len(paths))
    if wrong:
        return wrong
    try:
        new = uploads.upload(cid, [uploads.read_file(p) for p in paths])
    except uploads.UploadError as e:
        return str(e)
    msg = get_message(cid, mid)
    wrong = problem(msg, len(new))
    if wrong:
        return wrong
    files = [*(msg.get("attachments") or []), *new]
    status, answer = uploads.api("PATCH", f"/channels/{cid}/messages/{mid}", {"attachments": files})
    if status != 200:
        why = answer.get("message") if isinstance(answer, dict) else None
        return f"Discord didn't edit the message ({': '.join(str(x) for x in (status or 'no answer', why) if x)})."
    return f"Your message now has {new[0]['filename'] if len(new) == 1 else f'{len(new)} more files'}."


def on_command(args):
    words = uploads.split_args(args)
    m = uploads.LINK.match(words[0]) if words else None
    if not m or not m.group(3) or len(words) < 2:
        return "Use: addattach <message link> <path> [more paths]  (quote paths with spaces)"
    missing = [p for p in words[1:] if not Path(p).expanduser().is_file()]
    if missing:
        return f"No file at {missing[0]}."
    cid, mid, paths = m.group(2), m.group(3), words[1:]
    _run(lambda: notify("**AddAttachments**: " + add(cid, mid, paths)))
    return "Uploading the file(s); big ones take a moment…"
