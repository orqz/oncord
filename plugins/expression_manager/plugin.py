# SPDX-License-Identifier: GPL-3.0-or-later
"""Copies the custom emojis of a message into its server.
It asks first, with the emojis' names and the server's, and only a yes adds them."""

import base64
import re

import oncord_guilds
from logs import log, what
from oncord_api import (
    CDN,
    Ask,
    Recent,
    api,
    ask_menu,
    download,
    fetch_message,
    menu_update,
    messages_in,
)

NAME = "ExpressionManager"
DESCRIPTION = "Copies the custom emojis of a message into its server, after asking you"
CATEGORY = "Servers & Members"
HOW = "Right-click the message, then oncord"
RESTART_NEEDED = False

EMOJI = re.compile(r"<(a?):(\w+)(?:~\d+)?:(\d+)>")
MAX_CLONES = 10
NAMES_MAX = 120  # characters of names in the question: a notice cuts long texts, and it has to show them all
KEEP = 5000
message_emojis = Recent(KEEP)  # message id -> (server id or None, {custom emoji id})
server_emojis = {}  # server id -> {emoji id}; a missing server isn't known yet


def clean_name(name):
    name = re.sub(r"[^\w]", "_", name or "")[:32]
    return name if len(name) >= 2 else (name + "__")[:2]


def emojis_of(msg):
    """[(name, id, animated)] of the text and the reactions, each emoji once."""
    found = [(n, i, bool(a)) for a, n, i in EMOJI.findall(msg.get("content") or "")]
    for r in msg.get("reactions") or []:
        e = (r or {}).get("emoji") or {}
        if e.get("id"):
            found.append((e.get("name") or "emoji", e["id"], bool(e.get("animated"))))
    return list({e[1]: e for e in found}.values())


def clone(emoji, gid):
    """Upload an emoji to a server; returns a line saying how it went."""
    name, eid, animated = emoji
    ext, mime = ("gif", "image/gif") if animated else ("png", "image/png")
    try:
        raw = download(f"{CDN}/emojis/{eid}.{ext}?size=128&quality=lossless", timeout=15, agent="Mozilla/5.0")
    except Exception as e:
        log.warning("ExpressionManager: a download failed: %s", what(e))
        return f"{name}: couldn't download it ({e.__class__.__name__})."
    body = {"name": clean_name(name), "image": f"data:{mime};base64," + base64.b64encode(raw).decode()}
    status, data = api("POST", f"/guilds/{gid}/emojis", body)
    if status in (200, 201) and isinstance(data, dict):
        return f"Cloned {name} as <{'a' if animated else ''}:{data.get('name')}:{data.get('id')}>"
    return f"{name}: Discord said {status or 'nothing'}" + (
        f" ({data.get('message')})" if isinstance(data, dict) and data.get("message") else ""
    )


def fitting(emojis):
    """The first emojis whose names fit in the question, at least one."""
    chosen = emojis[:MAX_CLONES]
    while len(chosen) > 1 and len(", ".join(e[0] for e in chosen)) > NAMES_MAX:
        chosen.pop()
    return chosen


def ask_clone(cid, mid):
    """The question before cloning. This only reads, and the yes uploads just the emojis it named."""
    status, ch = api("GET", f"/channels/{cid}")
    gid = ch.get("guild_id") if status == 200 and isinstance(ch, dict) else None
    if not gid:
        return "That message isn't in a server."
    msg, _problem = fetch_message(cid, mid)
    if not msg:
        return "Couldn't read that message."
    emojis = emojis_of(msg)
    status, have = api("GET", f"/guilds/{gid}/emojis")
    if status == 200 and isinstance(have, list):
        ids = {str(e.get("id")) for e in have if isinstance(e, dict)}
        emojis = [e for e in emojis if str(e[1]) not in ids]
    if not emojis:
        return "No custom emoji there that this server doesn't have."
    chosen, server = fitting(emojis), oncord_guilds.guild_name(gid, ask=True) or "this server"
    names, left = ", ".join(e[0] for e in chosen), len(emojis) - len(chosen)
    return Ask(
        f"Add {names} to {server[:40]}?" + (f" ({left} more after that)" if left else ""),
        f"Yes, Add {len(chosen)} Emoji{'' if len(chosen) == 1 else 's'} to {server}",
        lambda: "\n".join(clone(e, gid) for e in chosen),
    )


def note_message(msg):
    mid = str(msg["id"])
    gid = msg.get("guild_id") or (oncord_guilds.channel(str(msg["channel_id"])) or {}).get("guild_id")
    ids = {i for _a, _n, i in EMOJI.findall(msg.get("content") or "")}
    ids |= {
        str(r["emoji"]["id"])
        for r in msg.get("reactions") or []
        if isinstance(r, dict) and isinstance(r.get("emoji"), dict) and r["emoji"].get("id")
    }
    old = message_emojis.pop(mid, None)
    if old and "reactions" not in msg:
        ids |= old[1]  # an edit carries no reactions
    message_emojis[mid] = (str(gid) if gid else None, ids)
    menu_update("message", mid)


def note_server(gid, emojis):
    if gid and isinstance(emojis, list):
        server_emojis[str(gid)] = {str(e.get("id")) for e in emojis if isinstance(e, dict) and e.get("id")}
        menu_update("message", *[m for m, (g, _ids) in list(message_emojis.items()) if g == str(gid)])


def can_clone(mid):
    """Has the message a custom emoji its server isn't known to have? None for a message we haven't seen."""
    got = message_emojis.get(mid)
    if got is None:
        return None
    gid, ids = got
    if not gid or not ids:
        return False
    have = server_emojis.get(gid)
    return have is None or bool(ids - have)


def on_dispatch(event, data):
    for msg in messages_in(event, data):
        note_message(msg)
    if not isinstance(data, dict):
        return False
    if event == "MESSAGE_REACTION_ADD" and (data.get("emoji") or {}).get("id") and data.get("message_id"):
        mid = str(data["message_id"])
        gid = data.get("guild_id")
        old = message_emojis.pop(mid, (str(gid) if gid else None, set()))
        message_emojis[mid] = (old[0], old[1] | {str(data["emoji"]["id"])})
        menu_update("message", mid)
    elif event in ("GUILD_CREATE", "GUILD_UPDATE") and "emojis" in data:
        note_server(data.get("id"), data["emojis"])
    elif event == "GUILD_EMOJIS_UPDATE":
        note_server(data.get("guild_id"), data.get("emojis"))
    elif event == "READY":
        for g in data.get("guilds") or []:
            if isinstance(g, dict) and "emojis" in g:
                note_server(g.get("id"), g["emojis"])
    return False


def on_response(req, data):
    path = req.oncord_path
    for msg in messages_in(data=data, path=path):
        note_message(msg)
    m = re.match(r"^/guilds/(\d+)/emojis$", path)
    if m and req.method == "GET":
        note_server(m.group(1), data)
    return False


ask_menu("message", NAME, "clone", "Clone Emojis Into This Server", ask_clone, icon="ReactionPlus", when=can_clone)
