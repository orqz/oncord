# SPDX-License-Identifier: GPL-3.0-or-later

import threading

from oncord_api import (
    MESSAGE_LINK,
    Recent,
    copy_text,
    download,
    fetch_message,
    menu_update,
    message_menu,
    messages_in,
    notify,
    user_action,
)

NAME = "CopyFileContents"
DESCRIPTION = "Copies the text of files attached to a message"
CATEGORY = "Utility"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False

MAX_BYTES = 256 * 1024  # per file
LIMIT = 3800
MEDIA = ("image/", "video/", "audio/")
LANGS = {
    "py": "py",
    "js": "js",
    "ts": "ts",
    "json": "json",
    "lua": "lua",
    "rs": "rs",
    "c": "c",
    "h": "c",
    "cpp": "cpp",
    "cs": "cs",
    "java": "java",
    "go": "go",
    "sh": "sh",
    "ps1": "powershell",
    "html": "html",
    "css": "css",
    "xml": "xml",
    "yml": "yaml",
    "yaml": "yaml",
    "toml": "toml",
    "ini": "ini",
    "md": "md",
    "sql": "sql",
    "diff": "diff",
    "patch": "diff",
    "kt": "kt",
    "rb": "rb",
    "php": "php",
    "log": "",
}


def attachment(url):
    """(bytes, cut?) of at most MAX_BYTES; raises on network errors."""
    data = download(url, limit=MAX_BYTES + 1)
    return data[:MAX_BYTES], len(data) > MAX_BYTES


def as_text(data, cut=False):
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


def code_block(text, filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    return "```{}\n{}\n```".format(LANGS.get(ext, ""), text.replace("```", "`\u200b``"))


def contents(cid, mid):
    msg, problem = fetch_message(cid, mid)
    if problem:
        return problem
    files = [a for a in msg.get("attachments") or [] if isinstance(a, dict) and a.get("url")]
    if not files:
        return "That message has no attachments."
    parts, room = [], LIMIT
    for a in files:
        name = a.get("filename") or "file"
        kind = a.get("content_type") or ""
        if kind.startswith(MEDIA):
            parts.append(f"**{name}**: not a text file ({kind}).")
            continue
        try:
            raw, cut = attachment(a["url"])
        except Exception as e:
            parts.append(f"**{name}**: couldn't download it ({e.__class__.__name__}).")
            continue
        text = as_text(raw, cut)
        if text is None:
            parts.append(f"**{name}**: binary file (or not UTF-8 text), nothing to copy.")
            continue
        if room <= 0:
            parts.append(f"**{name}**: no room left in this message.")
            continue
        if len(text) > room:
            text, cut = text[:room], True
        room -= len(text)
        note = " (cut: only the start is shown)" if cut else ""
        parts.append(f"**{name}**{note}\n{code_block(text, name)}")
    return "\n".join(parts)


def run(cid, mid):
    try:
        notify(contents(cid, mid))
    except Exception as e:
        notify(f"CopyFileContents failed: {e}")


def on_command(args):
    m = MESSAGE_LINK.search(args or "")
    if not m:
        return "Use: `filecontents <message link>` (right-click a message → Copy Message Link)."
    threading.Thread(
        target=user_action(run), args=(m.group(1), m.group(2)), daemon=True, name="oncord-filecontents"
    ).start()
    return "Reading the attachments…"


KEEP = 5000
has_files = Recent(KEEP)  # message id -> whether it has a file that may be text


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


def on_dispatch(event, data):
    for msg in messages_in(event, data):
        note(msg)
    return False


def on_response(req, data):
    for msg in messages_in(data=data, path=getattr(req, "oncord_path", "")):
        note(msg)
    return False


message_menu(NAME, "copy", "Copy File Text", menu_copy, icon="Copy", when=lambda mid: has_files.get(mid))
