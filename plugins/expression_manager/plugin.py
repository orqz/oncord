# SPDX-License-Identifier: GPL-3.0-or-later
"""Copies a custom emoji or a sticker into a server you choose, only after a yes to a question that names both.
Servers whose roles READY left out can't be offered."""

import base64
import re

import oncord_guilds
from logs import log, what
from oncord_api import (
    CDN,
    Ask,
    Recent,
    WithFile,
    api,
    ask_menu,
    download,
    fetch_message,
    menu_update,
    messages_in,
    remove_entries,
)

NAME = "ExpressionManager"
DESCRIPTION = "Copies custom emojis and stickers into your servers, after asking you"
CATEGORY = "Servers & Members"
HOW = "Right-click the emoji or the sticker itself in chat"
RESTART_NEEDED = False

EMOJI = re.compile(r"<(a?):(\w+)(?:~\d+)?:(\d+)>")
MAX_CLONES = 10
MAX_SERVERS = 15
ADD_EMOJIS = 1 << 30 | 1 << 43  # Manage Expressions, Create Expressions
SUBMENU = "Clone This Emoji"
SERVER_EVENTS = (
    "READY",
    "READY_SUPPLEMENTAL",
    "GUILD_CREATE",
    "GUILD_UPDATE",
    "GUILD_DELETE",
    "GUILD_ROLE_UPDATE",
    "GUILD_MEMBER_UPDATE",
)
NAMES_MAX = 120  # characters: a notice cuts long texts, and it has to show them all
STICKERS = {
    1: ("png", "image/png"),
    2: ("png", "image/png"),
    4: ("gif", "image/gif"),
}  # by format; 3 is Lottie, which few servers may add
STICKER_BYTES = 512 * 1024  # the most Discord takes
STICKER_SUBMENU = "Clone This Sticker"
KEEP = 5000
message_stickers = Recent(KEEP)  # message id -> (server id or None, the sticker)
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
    """Returns a line saying how it went."""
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


NOTHING_NEW = "No custom emoji there that this server doesn't have."


def fitting(emojis):
    """The first emojis whose names fit in the question."""
    chosen = emojis[:MAX_CLONES]
    while len(chosen) > 1 and len(", ".join(e[0] for e in chosen)) > NAMES_MAX:
        chosen.pop()
    return chosen


def ask_clone(cid, mid):
    """This only reads, and the yes uploads just the emojis it named."""
    status, ch = api("GET", f"/channels/{cid}")
    gid = ch.get("guild_id") if status == 200 and isinstance(ch, dict) else None
    if not gid:
        return "That message isn't in a server."
    return ask_into(gid, cid, mid)


def ask_into(gid, cid, mid, only=None):
    """only: the id of the one emoji to copy."""
    msg, _problem = fetch_message(cid, mid)
    if not msg:
        return "Couldn't read that message."
    emojis = [e for e in emojis_of(msg) if only in (None, str(e[1]))]
    status, have = api("GET", f"/guilds/{gid}/emojis")
    if status == 200 and isinstance(have, list):
        ids = {str(e.get("id")) for e in have if isinstance(e, dict)}
        emojis = [e for e in emojis if str(e[1]) not in ids]
    if not emojis:
        return f"{oncord_guilds.guild_name(gid) or 'This server'} has that emoji already." if only else NOTHING_NEW
    chosen, server = fitting(emojis), oncord_guilds.guild_name(gid, ask=True) or "this server"
    names, left = ", ".join(e[0] for e in chosen), len(emojis) - len(chosen)
    return Ask(
        f"Add {names} to {server[:40]}?" + (f" ({left} more after that)" if left else ""),
        f"Yes, Add {len(chosen)} Emoji{'' if len(chosen) == 1 else 's'} to {server}",
        lambda: "\n".join(clone(e, gid) for e in chosen),
    )


def sticker_of(msg):
    """None if it isn't one a server may have."""
    for s in msg.get("sticker_items") or []:
        if isinstance(s, dict) and s.get("format_type") in STICKERS and str(s.get("id", "")).isdigit():
            return s
    return None


def clone_sticker(sticker, gid, server):
    """Returns a line saying how it went."""
    ext, mime = STICKERS[sticker["format_type"]]
    name = sticker["name"]
    host = "https://media.discordapp.net" if ext == "gif" else CDN
    try:
        raw = download(f"{host}/stickers/{sticker['id']}.{ext}", timeout=15, limit=STICKER_BYTES + 1)
    except Exception as e:
        log.warning("ExpressionManager: a download failed: %s", what(e))
        return f"{name}: couldn't download it ({e.__class__.__name__})."
    if len(raw) > STICKER_BYTES:
        return f"{name} is too big for Discord to take."
    fields = {"name": name, "tags": sticker["tags"], "description": sticker["description"]}
    status, data = api("POST", f"/guilds/{gid}/stickers", WithFile(fields, (f"sticker.{ext}", mime, raw)))
    if status in (200, 201):
        return f"Cloned the sticker {name} into {server}."
    why = data.get("message") if isinstance(data, dict) else None
    return f"{name}: Discord said {status or 'nothing'}" + (f" ({why})" if why else "")


def ask_sticker(gid, mid):
    _gid, sticker = message_stickers.get(mid) or (None, None)
    if not sticker:
        return "Couldn't read that sticker."
    status, full = api("GET", f"/stickers/{sticker['id']}")
    full = full if status == 200 and isinstance(full, dict) else {}
    server = oncord_guilds.guild_name(gid, ask=True) or "this server"
    if str(full.get("guild_id")) == gid:
        return f"{server} has that sticker already."
    name = str(full.get("name") or sticker.get("name") or "sticker")[:30].ljust(2, "_")
    chosen = {
        "id": str(sticker["id"]),
        "format_type": sticker["format_type"],
        "name": name,
        "tags": str(full.get("tags") or name)[:200],
        "description": str(full.get("description") or ""),
    }
    return Ask(
        f"Add the sticker {chosen['name']} to {server[:40]}?",
        f"Yes, Add the Sticker to {server}",
        lambda: clone_sticker(chosen, gid, server),
    )


def sticker_here(cid, mid):
    gid = (message_stickers.get(mid) or (None,))[0]
    return ask_sticker(gid, mid) if gid else "That message isn't in a server."


def sticker_into(gid):
    return lambda cid, mid: ask_sticker(gid, mid)


def has_sticker(mid):
    return mid in message_stickers


def sticker_in_server(mid):
    return may_add((message_stickers.get(mid) or (None,))[0])


def offer_sticker(action, label, question, when):
    ask_menu("message", NAME, action, label, question, icon="Sticker", when=when, submenu=STICKER_SUBMENU)


def may_add(gid):
    """Can you add emojis and stickers there? Yes as long as oncord doesn't know."""
    return bool(gid) and oncord_guilds.may(gid, ADD_EMOJIS) is not False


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
    sticker = sticker_of(msg)
    if sticker:
        message_stickers[mid] = (str(gid) if gid else None, sticker)
    menu_update("message", mid)
    menu_update("emoji", mid)


def note_server(gid, emojis):
    if gid and isinstance(emojis, list):
        server_emojis[str(gid)] = {str(e.get("id")) for e in emojis if isinstance(e, dict) and e.get("id")}
        menu_update("message", *[m for m, (g, _ids) in list(message_emojis.items()) if g == str(gid)])


def can_clone(mid):
    """Has the message a custom emoji its server isn't known to have? None: not seen."""
    got = message_emojis.get(mid)
    if got is None:
        return None
    gid, ids = got
    if not ids or not may_add(gid):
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
    if event in SERVER_EVENTS:
        offer_servers()
    return False


def on_response(req, data):
    path = req.oncord_path
    for msg in messages_in(data=data, path=path):
        note_message(msg)
    m = re.match(r"^/guilds/(\d+)/emojis$", path)
    if m and req.method == "GET":
        note_server(m.group(1), data)
    return False


def ask_here(cid, mid, emoji):
    gid = (oncord_guilds.channel(cid, ask=True) or {}).get("guild_id")
    return ask_into(gid, cid, mid, emoji) if gid else "That message isn't in a server."


def in_server(mid):
    got = message_emojis.get(mid)
    return None if got is None else may_add(got[0])


offered = []


def offer_servers():
    ids = [g for g in oncord_guilds.guild_ids() if oncord_guilds.may(g, ADD_EMOJIS) and oncord_guilds.guild_name(g)]
    ids = sorted(ids, key=lambda g: oncord_guilds.guild_name(g).lower())[:MAX_SERVERS]
    names = [(g, oncord_guilds.guild_name(g)) for g in ids]
    if names == offered:
        return
    offered[:] = names
    remove_entries("emoji", NAME)
    remove_entries("message", NAME)
    offer_message()
    ask_menu("emoji", NAME, "here", "Into This Server", ask_here, icon="ReactionPlus", when=in_server, submenu=SUBMENU)
    for gid, name in names:
        ask_menu("emoji", NAME, gid, f"Into {name}", asker(gid), icon="ReactionPlus", submenu=SUBMENU)
        offer_sticker(f"sticker-{gid}", f"Into {name}", sticker_into(gid), has_sticker)
    menu_update("emoji", *list(message_emojis))
    menu_update("message", *list(message_emojis))


def offer_message():
    ask_menu("message", NAME, "clone", "Clone Emojis Into This Server", ask_clone, icon="ReactionPlus", when=can_clone)
    offer_sticker("sticker-here", "Into This Server", sticker_here, sticker_in_server)


def asker(gid):
    return lambda cid, mid, emoji: ask_into(gid, cid, mid, emoji)


ask_menu("emoji", NAME, "here", "Into This Server", ask_here, icon="ReactionPlus", when=in_server, submenu=SUBMENU)
offer_message()
