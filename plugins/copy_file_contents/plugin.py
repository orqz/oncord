# SPDX-License-Identifier: GPL-3.0-or-later
"""A button on messages with text files that copies their text."""

from logs import log, what
from oncord_api import (
    Recent,
    copy_text,
    download,
    fetch_message,
    menu_update,
    message_button,
    message_menu,
    watch_messages,
)

NAME = "CopyFileContents"
DESCRIPTION = "Copies the text of files attached to messages loaded since you switched it on"
CATEGORY = "Utility"
HOW = None
RESTART_NEEDED = False

MAX_BYTES = 256 * 1024  # per file
MEDIA = ("image/", "video/", "audio/")
KEEP = 5000
has_files = Recent(KEEP)  # message id -> whether it has a file that may be text


def attachment(url):
    """(bytes, cut?) of at most MAX_BYTES; raises on network errors."""
    data = download(url, limit=MAX_BYTES + 1)
    return data[:MAX_BYTES], len(data) > MAX_BYTES


def as_text(data, cut=False):
    """None if it looks binary (or isn't UTF-8/UTF-16)."""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        try:
            return data[: len(data) // 2 * 2].decode("utf-16")
        except UnicodeDecodeError:
            return None
    if b"\x00" in data[:8192]:
        return None
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        if cut and e.start >= len(data) - 3:  # cut inside the last character
            return data[: e.start].decode("utf-8-sig")
        return None


def text_files(msg):
    return [
        a
        for a in msg.get("attachments") or []
        if isinstance(a, dict) and a.get("url") and not (a.get("content_type") or "").startswith(MEDIA)
    ]


def menu_copy(cid, mid):
    msg, problem = fetch_message(cid, mid)
    if problem:
        return problem
    texts, names, short = [], [], False
    for a in text_files(msg):
        try:
            raw, cut = attachment(a["url"])
        except Exception as e:
            log.warning("CopyFileContents: a download failed: %s", what(e))
            return "Couldn't download {} ({}).".format(a.get("filename") or "the file", e.__class__.__name__)
        text = as_text(raw, cut)
        if text is not None:
            texts.append(text)
            names.append(a.get("filename") or "file")
            short |= cut
    if not texts:
        return "That message has no text file."
    if not copy_text("\n".join(texts)):
        return "Couldn't reach the clipboard."
    return "Copied the text of {}{}.".format(", ".join(names), " (only the start: it's a big file)" if short else "")


def note(msg):
    mid = str(msg["id"])
    has_files[mid] = bool(text_files(msg))
    menu_update("message", mid)
    menu_update("button", mid)


EVENTS, on_dispatch, on_response = watch_messages(note)


message_button(NAME, "copy", "Copy File Text", menu_copy, icon="Copy", when=lambda mid: has_files.get(mid))
message_menu(NAME, "copy", "Copy File Text", menu_copy, icon="Copy", when=lambda mid: has_files.get(mid))
