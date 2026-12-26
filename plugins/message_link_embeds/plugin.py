# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows a preview of a linked message, as an embed added on its way to Phoenix. An unknown one is fetched while the
message's channel is open, one at a time. Only links to your servers and DMs are asked for, never to channels you
can't open."""

import collections
import itertools
import json
import re
import threading
import time

import hidden_channels
import oncord_guilds
from logs import log
from oncord_api import (
    CDN,
    OpenLookups,
    Recent,
    api,
    default_avatar,
    define_settings,
    guild_names,
    id_list,
    send_event,
    server_name,
)

NAME = "MessageLinkEmbeds"
DESCRIPTION = "Shows the message behind a message link"
CATEGORY = "Chat"

SETTINGS = define_settings(
    NAME,
    {
        "automodEmbeds": {
            "type": "select",
            "label": "Small previews",
            "description": "One line for who and where, no time, and a small picture",
            "default": "never",
            "options": [("never", "Never"), ("prefer", "When everything fits"), ("always", "Always")],
        },
        "listMode": {
            "type": "select",
            "label": "List mode",
            "description": "Whether links to the listed places are skipped or the only ones shown",
            "default": "blacklist",
            "options": [("blacklist", "Blacklist"), ("whitelist", "Whitelist")],
        },
        "idList": {
            "type": "string",
            "label": "ID list",
            "description": "Server, channel or user IDs, separated by commas",
            "default": "",
        },
    },
)

# not inside <...>: that's how you ask Discord for no preview
LINK = re.compile(
    r"(?<![<\w])https?://(?:www\.|ptb\.|canary\.)?discord(?:app)?\.com/channels/"
    r"(@me|[0-9]{17,20})/([0-9]{17,20})/([0-9]{17,20})"
)
MESSAGES = re.compile(r"^/channels/(\d+)/messages$")
MAX_LINKS = 5
KEEP = 2000
GAP = 1.5  # seconds between requests; they're automatic, so keep it slow
SPOILER = 1 << 3  # attachment flag
TEXT_DISPLAY = 10  # a component
NAMES_AGE = 24 * 3600  # seconds
NAMES_MAX = 3
DESC_MAX = 4096
SMALL_MAX = 300  # characters

cache = Recent(KEEP)  # (channel id, message id) -> message, or None (Discord won't show it)
seen = Recent(KEEP)  # (channel id, message id) -> message
channels = {}  # channel id -> {"name", "type", "guild_id", "recipients"}
guilds = {}  # server id -> name
guild_of = {}  # channel id -> server id (a message list doesn't say)
lock = threading.Lock()
lookups = OpenLookups(NAME, lock)  # (channel id, message id)


def avatar_url(user):
    uid = str(user.get("id") or 0)
    if user.get("avatar"):
        ext = "gif" if str(user["avatar"]).startswith("a_") else "png"
        return f"{CDN}/avatars/{uid}/{user['avatar']}.{ext}?size=128"
    return default_avatar(uid, user.get("discriminator"))


def is_picture(attachment):
    hidden = (attachment.get("flags") or 0) & SPOILER or str(attachment.get("filename")).startswith("SPOILER_")
    return str(attachment.get("content_type")).startswith("image/") and not hidden


def pictures(files, embeds):
    """What can be the preview's picture, best first."""
    yield from filter(is_picture, files)
    for e in embeds:
        yield e.get("image")
        if e.get("type") in ("image", "gifv"):  # elsewhere the thumbnail is only decoration
            yield e.get("thumbnail")


def as_image(media):
    return {k: media[k] for k in ("url", "proxy_url", "width", "height") if media.get(k)}


def in_place_of_text(files, embeds):
    """File names, embed titles."""
    names = ["`{}`".format(str(f.get("filename") or "file").replace("`", "'")) for f in files if not is_picture(f)]
    names += [str(e["title"]) for e in embeds if e.get("title")]
    if not names:
        return ""
    more = len(names) - NAMES_MAX
    return "Sent " + ", ".join(names[:NAMES_MAX]) + (f" and {more} more" if more > 0 else "")


def texts_in(components):
    """The text displays, in order, also in containers and sections. Not behind a spoiler."""
    for c in components or []:
        if isinstance(c, dict) and not c.get("spoiler"):
            if c.get("type") == TEXT_DISPLAY and c.get("content"):
                yield str(c["content"])
            yield from texts_in(c.get("components"))


def where(cid, gid):
    """Which server and channel, or which DM."""
    c = channels.get(cid) or {}
    ctype = c.get("type")
    if ctype == 1:
        return "Direct Message" + (f" - {c['recipients']}" if c.get("recipients") else "")
    if ctype == 3:
        return "Group DM" + (
            f" - {c.get('name') or c.get('recipients')}" if c.get("name") or c.get("recipients") else ""
        )
    gid = gid if gid and gid != "@me" else c.get("guild_id") or guild_of.get(cid)
    server = guilds.get(gid) or guild_names(ask=False).get(gid) or "Server"  # READY often has no names
    return f"{server} - #{c['name']}" if c.get("name") else server


def server_icon(cid, gid):
    gid = gid if gid and gid != "@me" else (channels.get(cid) or {}).get("guild_id")
    picture = (oncord_guilds.guild(gid) or {}).get("icon") if gid else None
    return f"{CDN}/icons/{gid}/{picture}.png?size=64" if picture else ""


def small(body, text, shown):
    """shown: how many pictures and embeds the preview has."""
    how = SETTINGS.store.automodEmbeds
    parts = sum(len(body.get(k) or []) for k in ("attachments", "embeds", "components"))
    return how == "always" or (how == "prefer" and parts <= shown and len(text) <= SMALL_MAX)


def make_embed(link_gid, cid, mid, linked):
    """None for a message of components without a text."""
    body = linked
    if not body.get("content") and not body.get("attachments") and body.get("message_snapshots"):
        snap = (body["message_snapshots"][0] or {}).get("message")  # a forward
        if isinstance(snap, dict):
            body = dict(snap, author=linked.get("author"), timestamp=snap.get("timestamp") or linked.get("timestamp"))
    author = body.get("author") or {}
    files, embeds = ([x for x in body.get(k) or [] if isinstance(x, dict)] for k in ("attachments", "embeds"))
    img = next((p for p in pictures(files, embeds) if isinstance(p, dict) and p.get("url")), None)
    text = body.get("content") or "\n".join(texts_in(body.get("components"))) or in_place_of_text(files, embeds)
    if body.get("components") and not text and not img:
        return None
    little = small(body, text, 1 if img else 0)
    most = SMALL_MAX if little else DESC_MAX
    if len(text) > most:
        text = text[: most - 1] + "…"
    link = f"https://discord.com/channels/{link_gid}/{cid}/{mid}"
    e = {
        "type": "rich",
        "author": {
            "name": author.get("global_name") or author.get("username") or "Unknown user",
            "url": link,
            "icon_url": avatar_url(author),
            "proxy_icon_url": avatar_url(author),
        },
    }
    if little:
        e["author"]["name"] += " - " + where(cid, link_gid)
    else:
        e["footer"] = {"text": where(cid, link_gid)}
        icon = server_icon(cid, link_gid)
        if icon:
            e["footer"].update(icon_url=icon, proxy_icon_url=icon)
    if text:
        e["description"] = text
    if img:
        e["thumbnail" if little else "image"] = as_image(img)
    if body.get("timestamp") and not little:
        e["timestamp"] = body["timestamp"]
    return e


def ours(embed):
    if not isinstance(embed, dict):
        return False
    a = embed.get("author")
    return embed.get("type") == "rich" and isinstance(a, dict) and bool(LINK.match(str(a.get("url") or "")))


def wanted(*ids):
    """Whether the list setting lets a link with these ids through."""
    listed = not id_list(SETTINGS.store.idList).isdisjoint(ids)
    return listed == (SETTINGS.store.listMode == "whitelist")


def links_in(msg):
    """[(server id or @me, channel id, message id)] to preview."""
    poster = str((msg.get("author") or {}).get("id"))
    servers = {(cid, mid): gid for gid, cid, mid in LINK.findall(msg.get("content") or "")}
    servers.pop((str(msg.get("channel_id")), str(msg.get("id"))), None)  # a link to itself
    links = ((gid, cid, mid) for (cid, mid), gid in servers.items() if wanted(gid, cid, poster))
    return list(itertools.islice(links, MAX_LINKS))


def may_see(gid, cid):
    c = oncord_guilds.channel(cid)
    if gid == "@me":
        return bool(c) and c["type"] in (1, 3)
    if gid not in oncord_guilds.guild_ids() or cid in hidden_channels.listed():
        return False
    return not c or (not c["hidden"] and c["guild_id"] in (None, gid))


def apply(msg):
    """True if the embeds changed."""
    before = msg.get("embeds") or []
    embeds = [e for e in before if not ours(e)]
    for gid, cid, mid in links_in(msg):
        linked = cache.get((cid, mid))
        embed = linked and make_embed(gid, cid, mid, linked)
        if embed:
            embeds.append(embed)
    if embeds == before:
        return False
    msg["embeds"] = embeds
    return True


def remember_seen(msg):
    if isinstance(msg, dict) and msg.get("id") and msg.get("channel_id") and "content" in msg and msg.get("author"):
        key = (str(msg["channel_id"]), str(msg["id"]))
        seen[key] = json.loads(json.dumps(msg))


def see(msg):
    """Adds the previews we know now, queues the rest. True if msg changed."""
    if not isinstance(msg, dict) or "embeds" not in msg or not msg.get("id") or not msg.get("channel_id"):
        return False
    if not msg.get("content"):
        return False
    if not msg.get("guild_id") and guild_of.get(str(msg["channel_id"])):
        msg["guild_id"] = guild_of[str(msg["channel_id"])]  # Phoenix ignores a server message's update without it
    with lock:
        for gid, cid, mid in links_in(msg):
            key = (cid, mid)
            if key in cache:
                continue
            if key in seen:
                cache[key] = seen[key]
                continue
            if may_see(gid, cid):
                lookups.add(key, msg)
        changed = apply(msg)
    return changed


def note_channel(c, gid=None):
    if not isinstance(c, dict) or not c.get("id"):
        return
    cid = str(c["id"])
    gid = str(c.get("guild_id") or gid or "") or None
    names = ", ".join(
        u.get("global_name") or u.get("username") or "" for u in c.get("recipients") or [] if isinstance(u, dict)
    )
    old = channels.get(cid) or {}
    channels[cid] = {
        "name": c.get("name") or old.get("name"),
        "type": c.get("type", old.get("type")),
        "guild_id": gid or old.get("guild_id"),
        "recipients": names or old.get("recipients"),
    }
    if gid:
        guild_of[cid] = gid


def note_guild(g):
    if not isinstance(g, dict) or not g.get("id"):
        return
    gid = str(g["id"])
    name = server_name(g)
    if name:
        guilds[gid] = name
    for c in (g.get("channels") or []) + (g.get("threads") or []):
        note_channel(c, gid)


def fetch(key):
    """The message, None if Discord won't show it, or "retry" (network, rate limit)."""
    cid, mid = key
    guild_names(max_age=NAMES_AGE)
    status, data = api("GET", f"/channels/{cid}/messages?limit=1&around={mid}")
    if status == 429:
        time.sleep(min(float((data or {}).get("retry_after") or 1), 10))
        return "retry"
    if status == 0:
        return "retry"
    msg = data[0] if status == 200 and isinstance(data, list) and data else None
    if not isinstance(msg, dict) or str(msg.get("id")) != mid:
        return None
    if (channels.get(cid) or {}).get("type") is None:
        note_channel(oncord_guilds.channel(cid))
    if (channels.get(cid) or {}).get("type") is None:
        s, ch = api("GET", f"/channels/{cid}")
        if s == 200 and isinstance(ch, dict):
            note_channel(ch)
    return msg


def look_up(key, tries):
    got = fetch(key)
    if got == "retry":
        tries[key] += 1
        with lock:
            if tries[key] < 3:
                lookups.again(key)
            else:
                tries.pop(key)
                lookups.done(key)  # not remembered: asked again next time it's seen
        return
    tries.pop(key, None)
    with lock:
        cache[key] = got
        redo = [m for m in lookups.done(key) if got and apply(m)]
    for m in redo:
        send_event("MESSAGE_UPDATE", m)


def worker():
    tries = collections.Counter()
    said = False
    while True:
        key = lookups.next()
        try:
            look_up(key, tries)
        except Exception:
            if not said:  # the next link would only say it again
                log.exception("MessageLinkEmbeds couldn't preview a message")
                said = True
            with lock:
                lookups.done(key)
        time.sleep(GAP)


threading.Thread(target=worker, daemon=True, name="oncord-messagelinkembeds").start()


EVENTS = (
    "READY",
    "GUILD_CREATE",
    "CHANNEL_CREATE",
    "CHANNEL_UPDATE",
    "THREAD_CREATE",
    "THREAD_UPDATE",
    "MESSAGE_CREATE",
    "MESSAGE_UPDATE",
)


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event == "READY":
        for g in data.get("guilds") or []:
            note_guild(g)
        users = {str(u.get("id")): u for u in data.get("users") or [] if isinstance(u, dict)}
        for c in data.get("private_channels") or []:
            if isinstance(c, dict) and not c.get("recipients") and c.get("recipient_ids"):
                c = dict(c, recipients=[users[i] for i in c["recipient_ids"] if i in users])
            note_channel(c)
    elif event == "GUILD_CREATE":
        note_guild(data)
    elif event in ("CHANNEL_CREATE", "CHANNEL_UPDATE", "THREAD_CREATE", "THREAD_UPDATE"):
        note_channel(data)
    elif event in ("MESSAGE_CREATE", "MESSAGE_UPDATE"):
        if data.get("guild_id") and data.get("channel_id"):
            guild_of[str(data["channel_id"])] = str(data["guild_id"])
        with lock:
            remember_seen(data)
        return see(data)
    return False


def on_response(req, data):
    m = MESSAGES.match(req.oncord_path)
    if req.method == "GET" and m and isinstance(data, list):
        changed = False
        with lock:
            for msg in data:
                remember_seen(msg)
        for msg in data:
            changed |= see(msg)
        return changed
    return False
