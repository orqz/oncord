# SPDX-License-Identifier: GPL-3.0-or-later

import base64
import re

import oncord_guilds
from oncord_api import (
    CDN,
    MESSAGE_LINK,
    Recent,
    api,
    define_settings,
    download,
    fetch_message,
    guild_names,
    ids_by_name,
    menu_update,
    message_menu,
    messages_in,
)

NAME = "ExpressionManager"
DESCRIPTION = "Copies the custom emojis of a message into its server"
CATEGORY = "Servers & Members"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "editAndDelete": {
            "type": "bool",
            "label": "Edit and delete",
            "description": "Lets you rename and remove your servers' emojis",
            "default": True,
            "hidden": True,
        },
        "stickerCopyAndOpen": {
            "type": "bool",
            "label": "Sticker copy and open",
            "description": "Offer copying or opening a sticker's image link",
            "default": True,
            "hidden": True,
        },
        "recents": {
            "type": "bool",
            "label": "Recents",
            "description": "Let you drop an emoji from the recently used row",
            "default": True,
            "hidden": True,
        },
    },
)

EMOJI = re.compile(r"<(a?):(\w+)(?:~\d+)?:(\d+)>")
MAX_CLONES = 10
KEEP = 5000
message_emojis = Recent(KEEP)  # message id -> (server id or None, {custom emoji id})
server_emojis = {}  # server id -> {emoji id}; a missing server isn't known yet


def clean_name(name):
    name = re.sub(r"[^\w]", "_", name or "")[:32]
    return name if len(name) >= 2 else (name + "__")[:2]


def find_guild(text):
    text = text.strip()
    if text.isdigit():
        return text, None
    names = guild_names()
    hits = ids_by_name(names, text)
    if len(hits) == 1:
        return hits[0], None
    return None, ("No server called that." if not hits else "Which one? " + ", ".join(names[g] for g in hits[:10]))


def emojis_from(spec):
    m = MESSAGE_LINK.search(spec)
    if m:
        cid, mid = m.groups()
        msg, _problem = fetch_message(cid, mid)
        if not msg:
            return None
        out = [(n, i, bool(a)) for a, n, i in EMOJI.findall(msg.get("content") or "")]
        for r in msg.get("reactions") or []:
            e = (r or {}).get("emoji") or {}
            if e.get("id"):
                out.append((e.get("name") or "emoji", e["id"], bool(e.get("animated"))))
        return list({i: (n, i, a) for n, i, a in out}.values())
    found = [(n, i, bool(a)) for a, n, i in EMOJI.findall(spec)]
    if found:
        return found
    if spec.isdigit():
        return [("emoji_" + spec[-4:], spec, False)]
    return []


def clone(emoji, gid, new_name=None):
    name, eid, animated = emoji
    ext, mime = ("gif", "image/gif") if animated else ("png", "image/png")
    try:
        raw = download(f"{CDN}/emojis/{eid}.{ext}?size=128&quality=lossless", timeout=15, agent="Mozilla/5.0")
    except Exception as e:
        return f"{name}: couldn't download it ({e.__class__.__name__})."
    body = {"name": clean_name(new_name or name), "image": f"data:{mime};base64," + base64.b64encode(raw).decode()}
    status, data = api("POST", f"/guilds/{gid}/emojis", body)
    if status in (200, 201) and isinstance(data, dict):
        return f"Cloned {name} as <{'a' if animated else ''}:{data.get('name')}:{data.get('id')}>"
    return f"{name}: Discord said {status or 'nothing'}" + (
        f" ({data.get('message')})" if isinstance(data, dict) and data.get("message") else ""
    )


def split_server_and_id(rest):
    words = rest.split()
    for i, w in enumerate(words):
        if i > 0 and re.fullmatch(r"\d+|<a?:\w+:\d+>", w):
            eid = EMOJI.search(w).group(3) if w.startswith("<") else w
            return " ".join(words[:i]), eid, " ".join(words[i + 1 :])
    return None, None, None


def on_command(args):
    a = (args or "").strip()
    action, _, rest = a.partition(" ")
    action = action.lower()
    if action == "clone":
        spec, _, tail = rest.strip().partition(" ")
        if not tail.strip():
            return "Use: emoji clone <emoji or message link> <server> [new name]"
        emojis = emojis_from(spec)
        if emojis is None:
            return "Couldn't read that message."
        if not emojis:
            return "No custom emoji there."
        words = tail.split()
        gid, err, new_name = None, None, None
        for cut in range(len(words), 0, -1):
            gid, err = find_guild(" ".join(words[:cut]))
            if gid:
                new_name = " ".join(words[cut:]) or None
                break
        if not gid:
            return err or "No server called that."
        emojis = emojis[:MAX_CLONES]
        return "\n".join(clone(e, gid, new_name if len(emojis) == 1 else None) for e in emojis)
    if action in ("rename", "edit", "delete"):
        if not SETTINGS.store.editAndDelete:
            return "Edit and delete are switched off (the editAndDelete setting)."
        server, eid, tail = split_server_and_id(rest)
        if not eid:
            return f"Use: emoji {action} <server> <emoji id>" + (" <new name>" if action != "delete" else "")
        gid, err = find_guild(server)
        if not gid:
            return err
        if action == "delete":
            status, data = api("DELETE", f"/guilds/{gid}/emojis/{eid}")
            return "Deleted." if status in (200, 204) else f"Discord said {status or 'nothing'}."
        if not tail.strip():
            return "Give the new name."
        status, data = api("PATCH", f"/guilds/{gid}/emojis/{eid}", {"name": clean_name(tail.strip())})
        return (
            f"Renamed to {data.get('name')}."
            if status == 200 and isinstance(data, dict)
            else f"Discord said {status or 'nothing'}."
        )
    return (
        "Use: emoji clone <emoji or message link> <server> [new name] · "
        "emoji rename <server> <emoji id> <new name> · emoji delete <server> <emoji id>"
    )


def menu_clone(cid, mid):
    status, ch = api("GET", f"/channels/{cid}")
    gid = ch.get("guild_id") if status == 200 and isinstance(ch, dict) else None
    if not gid:
        return "That message isn't in a server."
    emojis = emojis_from(f"https://discord.com/channels/{gid}/{cid}/{mid}")
    if emojis is None:
        return "Couldn't read that message."
    status, have = api("GET", f"/guilds/{gid}/emojis")
    if status == 200 and isinstance(have, list):
        ids = {str(e.get("id")) for e in have if isinstance(e, dict)}
        emojis = [e for e in emojis if str(e[1]) not in ids]
    if not emojis:
        return "No custom emoji there that this server doesn't have."
    return "\n".join(clone(e, gid) for e in emojis[:MAX_CLONES])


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
    path = getattr(req, "oncord_path", "")
    for msg in messages_in(data=data, path=path):
        note_message(msg)
    m = re.match(r"^/guilds/(\d+)/emojis$", path)
    if m and req.method == "GET":
        note_server(m.group(1), data)
    return False


message_menu(NAME, "clone", "Clone Emojis Into This Server", menu_clone, icon="ReactionPlus", when=can_clone)
