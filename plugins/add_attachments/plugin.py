# SPDX-License-Identifier: GPL-3.0-or-later
"""Adds files to a message you have already sent, from its button or its menu.

The system's own window picks them (core/file_picker.py), then a dialog asks once more. Only a yes sends anything:
Discord gives each file an upload address, the file goes there, and an edit adds it to the message. Discord decides what
is too large or not allowed, before a byte is uploaded. Files the message has stay: the edit names them all.
"""

import itertools
import sys
import threading
import urllib.error

import dialogs
import file_picker
from logs import log, what
from oncord_api import (
    EPHEMERAL,
    IS_VOICE_MESSAGE,
    Ask,
    Recent,
    api,
    ask_menu,
    fetch_message,
    hooks,
    menu_click,
    menu_update,
    message_button,
    my_id,
    notify,
    upload,
    user_action,
    watch_messages,
)

NAME = "AddAttachments"
DESCRIPTION = "Adds files to a message you've already sent"
CATEGORY = "Chat"
HOW = None
NATIVE = True
PARTLY_NATIVE = True
RESTART_NEEDED = False

MOST = 10  # files on a message, Discord's limit
PLAIN, REPLY = 0, 19  # message types
FORWARD = 1  # message_reference.type
TOO_LARGE = 40005  # Discord's error code
SLOW = 20 * 1024 * 1024  # bytes in all from which a notice says that it takes a while

mine = Recent(5000)  # id of a message of yours that can have files -> (its text, how many it has)
question = {}  # the open dialog's: {"id", "do"}
_numbers = itertools.count(1)


def takes_files(msg):
    return (
        str((msg.get("author") or {}).get("id")) == str(my_id())
        and msg.get("type", PLAIN) in (PLAIN, REPLY)
        and not (msg.get("flags") or 0) & (IS_VOICE_MESSAGE | EPHEMERAL)
        and not msg.get("poll")
        and not msg.get("webhook_id")
        and (msg.get("message_reference") or {}).get("type") != FORWARD
    )


def note(msg):
    mid = str(msg["id"])
    if takes_files(msg):
        mine[mid] = (msg.get("content") or "", len(msg.get("attachments") or []))
    elif msg.get("author"):
        mine.pop(mid, None)
    menu_update("message", mid)
    menu_update("button", mid)


EVENTS, on_dispatch, on_response = watch_messages(note)


def has_room(mid):
    return mid in mine and mine[mid][1] < MOST


def files_of(n):
    return "1 file" if n == 1 else f"{n} files"


def size_of(n):
    units = ["bytes", "KB", "MB", "GB"]
    while n >= 1000 and len(units) > 1:
        n /= 1000
        units.pop(0)
    return f"{n:.1f} {units[0]}" if n < 10 and units[0] != "bytes" else f"{n:.0f} {units[0]}"


def full(count):
    if count >= MOST:
        return f"That message has {MOST} files already, the most Discord allows."
    return f"That message has room for {files_of(MOST - count)} more. Nothing was added."


def choose(cid, mid):
    """The menu entry: pick files, then ask. Where no dialog can be drawn, ask_menu() asks."""
    text, count = mine.get(mid, ("", MOST))
    if count >= MOST:
        return full(count)
    paths = file_picker.pick("Add files to your message", many=True)
    if paths is None:
        return "Couldn't open a window to pick files. On Linux it needs a desktop portal, zenity or kdialog."
    if not paths:
        return None
    if count + len(paths) > MOST:
        return full(count)
    files = []
    for path in paths:
        try:
            size = path.stat().st_size if path.is_file() else 0
        except OSError:
            size = 0
        if not size:
            return f"{path.name} is empty or can't be read. Nothing was added."
        files.append((path, size))

    title = f"Add {files_of(len(files))} to this message?"
    yes = f"Add {files_of(len(files)).title()}"
    number = str(next(_numbers))
    question.update(id=number, do=lambda: add(cid, mid, files))
    if dialogs.show(
        NAME,
        title,
        " ".join(text.split()) or "A message without text",
        fields=[(size_of(size), path.name) for path, size in files],
        buttons=[(yes, f"add {number}"), ("Cancel", "")],
        once=True,
    ):
        return None
    names = ", ".join(path.name for path, _ in files)
    return Ask(f"{title} {names}", f"Yes, {yes}", lambda: add(cid, mid, files))


def on_command(args):
    """The dialog's yes."""
    word, _, number = args.partition(" ")
    if word != "add" or question.get("id") != number:
        return
    do = question["do"]
    question.clear()

    def run():
        problem = do()
        if problem:
            notify(problem)

    threading.Thread(target=user_action(run), daemon=True, name="oncord-add-files").start()


def said(status, data):
    """What Discord's refusal was, as the end of a sentence."""
    if not isinstance(data, dict):
        data = {}
    if data.get("code") == TOO_LARGE or status == 413:
        return "Discord says that's too large for your account."
    if data.get("oncord"):
        return "Too many requests at the moment. Try again in a minute."
    return f"Discord said {status or 'nothing'}" + (f": {data['message']}" if data.get("message") else ".")


def renamed(names):
    """The names to upload under: AnonymiseFileNames' while that is on."""
    other = sys.modules.get("oncord_plugin_anonymise_file_names")
    if other is None or not hooks["plugin_enabled"](other.NAME):
        return names
    items = [{"filename": n} for n in names]
    other.rename(items, done=True)
    return [i["filename"] for i in items]


def add(cid, mid, files):
    """Upload the files and edit the message. Returns what went wrong; None if it worked, as you see that."""
    msg, problem = fetch_message(cid, mid)
    if not msg:
        return f"No files were added. {problem}"
    if not takes_files(msg):
        return "No files were added: that message can't have any."
    old = msg.get("attachments") or []
    if len(old) + len(files) > MOST:
        return full(len(old))
    if sum(size for _, size in files) > SLOW:
        notify(f"Uploading {files_of(len(files))}. They show in your message when it's done.")

    names = renamed([path.name for path, _ in files])
    ask = [
        {"id": str(i), "filename": name, "file_size": size, "is_clip": False}
        for i, (name, (_, size)) in enumerate(zip(names, files, strict=True))
    ]
    status, data = api("POST", f"/channels/{cid}/attachments", {"files": ask})
    slots = {str(s.get("id")): s for s in (data.get("attachments") if isinstance(data, dict) else None) or []}
    if status != 200 or set(slots) != {a["id"] for a in ask}:
        return f"No files were added. {said(status, data)}"
    for a, (path, size) in zip(ask, files, strict=True):
        try:
            upload(slots[a["id"]].get("upload_url"), path, size)
        except OSError as e:
            code = f" {e.code}" if isinstance(e, urllib.error.HTTPError) else ""
            log.warning("AddAttachments: an upload failed: %s%s", what(e), code)
            return f"No files were added: {path.name} couldn't be uploaded."
    new = [
        {"id": a["id"], "filename": a["filename"], "uploaded_filename": slots[a["id"]].get("upload_filename")}
        for a in ask
    ]
    status, data = api("PATCH", f"/channels/{cid}/messages/{mid}", {"attachments": old + new}, timeout=60)
    if status == 200:
        return None
    if not status:
        return "Discord didn't answer. Look at your message to see if the files are there."
    return f"No files were added. {said(status, data)}"


def from_button(cid, mid):
    menu_click("message", NAME, "add", cid, mid)


ask_menu("message", NAME, "add", "Add Files", choose, icon="Upload", when=has_room)
message_button(NAME, "add", "Add Files", from_button, icon="Upload", when=has_room)
