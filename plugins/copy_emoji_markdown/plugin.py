# SPDX-License-Identifier: GPL-3.0-or-later
"""Copies the code of a custom emoji, <:name:id> or <a:name:id>. The entry under oncord also takes those of a
message's reactions, which have no menu."""

import re

from oncord_api import (
    Recent,
    copy_text,
    define_settings,
    emoji_menu,
    fetch_message,
    menu_update,
    message_menu,
    messages_in,
)

NAME = "CopyEmojiMarkdown"
DESCRIPTION = "Copies the text code of an emoji"
LABEL = "Copy Emoji Codes"
CATEGORY = "Chat"
HOW = "Right-click the emoji itself in chat"
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "copyUnicode": {
            "type": "bool",
            "label": "Copy built-in emojis as characters",
            "description": "Copies built-in emojis too, not only the ones servers made",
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


def menu_copy_one(cid, mid, emoji):
    """emoji: the id of a server's own, or the character."""
    if not emoji.isdigit():
        if not SETTINGS.store.copyUnicode:
            return "That's a built-in emoji, and copying those is off in the plugin's settings."
        code = emoji
    else:
        msg, _problem = fetch_message(cid, mid)
        code = next((e for e in emojis_of(msg or {}) if e.endswith(f":{emoji}>")), None)
        if not code:
            return "Couldn't read that message."
    shown = f"`{code}`" if emoji.isdigit() else code
    return f"Copied {shown}" if copy_text(code) else f"Couldn't reach the clipboard; here it is: {shown}"


def remember(mid, yes):
    has_custom[mid] = yes
    menu_update("message", mid)


def note(msg):
    mid = str(msg["id"])
    yes = any(e.startswith("<") for e in emojis_of(msg))
    if "reactions" not in msg and has_custom.get(mid):
        yes = True  # an edit carries no reactions, they may still have one
    remember(mid, yes)


EVENTS = ("MESSAGE_REACTION_ADD", "MESSAGE_CREATE", "MESSAGE_UPDATE")


def on_dispatch(event, data):
    for msg in messages_in(event, data):
        note(msg)
    if event == "MESSAGE_REACTION_ADD" and isinstance(data, dict) and (data.get("emoji") or {}).get("id"):
        if data.get("message_id"):
            remember(str(data["message_id"]), True)
    return False


def on_response(req, data):
    for msg in messages_in(data=data, path=req.oncord_path):
        note(msg)
    return False


emoji_menu(NAME, "one", "Copy Emoji Code", menu_copy_one, icon="Copy")
message_menu(NAME, "copy", "Copy Emoji Codes", menu_copy, icon="Copy", when=lambda mid: has_custom.get(mid))
