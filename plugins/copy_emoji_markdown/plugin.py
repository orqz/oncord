# SPDX-License-Identifier: GPL-3.0-or-later

import re

from oncord_api import (
    MESSAGE_LINK,
    Recent,
    copy_text,
    define_settings,
    fetch_message,
    menu_update,
    message_menu,
    messages_in,
)

NAME = "CopyEmojiMarkdown"
DESCRIPTION = "Copies the text codes of a message's custom emojis"
LABEL = "Copy Emoji Codes"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "copyUnicode": {
            "type": "bool",
            "label": "Copy built-in emojis as characters",
            "description": "Copies a built-in emoji itself rather than its name",
            "default": True,
        },
    },
)

EMOJI = re.compile(r"<(a?):(\w+)(?:~\d+)?:(\d+)>")
KEEP = 5000
has_custom = Recent(KEEP)  # message id -> whether it has a custom emoji


def markdown(name, eid, animated):
    name = re.sub(r"~\d+$", "", name or "emoji")
    return f"<{'a' if animated else ''}:{name}:{eid}>"


def emojis_of(msg):
    out = []
    texts = [msg.get("content") or ""]
    for s in msg.get("message_snapshots") or []:
        texts.append(((s or {}).get("message") or {}).get("content") or "")
    for t in texts[:1]:
        out += [markdown(n, i, a) for a, n, i in EMOJI.findall(t)]
    for r in msg.get("reactions") or []:
        e = (r or {}).get("emoji") or {}
        if e.get("id"):
            out.append(markdown(e.get("name"), e["id"], e.get("animated")))
        elif e.get("name") and SETTINGS.store.copyUnicode:
            out.append(e["name"])
    for t in texts[1:]:
        out += [markdown(n, i, a) for a, n, i in EMOJI.findall(t)]
    return list(dict.fromkeys(out))


def on_command(args):
    args = args or ""
    m = MESSAGE_LINK.search(args)
    if m:
        msg, _problem = fetch_message(m.group(1), m.group(2))
        if not msg:
            return "Couldn't read that message."
        found = emojis_of(msg)
        if not found:
            return "That message has no custom emojis."
    else:
        found = list(dict.fromkeys(markdown(n, i, a) for a, n, i in EMOJI.findall(args)))
        if not found:
            return "Use: emojimd <message link> (or paste an emoji)"
    return "\n".join(f"`{e}`" if e.startswith("<") else e for e in found)


def menu_copy(cid, mid):
    msg, _problem = fetch_message(cid, mid)
    if not msg:
        return "Couldn't read that message."
    found = emojis_of(msg)
    if not found:
        return "That message has no custom emojis."
    shown = " ".join(f"`{e}`" if e.startswith("<") else e for e in found)
    if copy_text(" ".join(found)):
        return "Copied " + shown
    return "Couldn't reach the clipboard; here it is: " + shown


def remember(mid, yes):
    has_custom[mid] = yes
    menu_update("message", mid)


def note(msg):
    mid = str(msg["id"])
    yes = any(e.startswith("<") for e in emojis_of(msg))
    if "reactions" not in msg and has_custom.get(mid):
        yes = True  # an edit carries no reactions, they may still have one
    remember(mid, yes)


def on_dispatch(event, data):
    for msg in messages_in(event, data):
        note(msg)
    if event == "MESSAGE_REACTION_ADD" and isinstance(data, dict) and (data.get("emoji") or {}).get("id"):
        if data.get("message_id"):
            remember(str(data["message_id"]), True)
    return False


def on_response(req, data):
    for msg in messages_in(data=data, path=getattr(req, "oncord_path", "")):
        note(msg)
    return False


message_menu(NAME, "copy", "Copy Emoji Codes", menu_copy, icon="Copy", when=lambda mid: has_custom.get(mid))
