# SPDX-License-Identifier: GPL-3.0-or-later
"""Sends emojis and stickers that need Nitro as a link to their picture. native.c writes what may be used where to
native-fake-nitro.txt. If one can't be swapped, the message goes out as Phoenix made it, and a notice says why.
Nothing tells Discord that you have Nitro."""

import re
import threading
from urllib.parse import unquote_plus

import chat_rows
import oncord_guilds
import oncord_native
from oncord_api import (
    EDIT_MESSAGE,
    MESSAGE_LISTS,
    Recent,
    define_settings,
    is_message,
    json_body,
    log_line,
    notify,
    outgoing_message,
    set_json_body,
    walk,
)

NAME = "FakeNitro"
DESCRIPTION = "Sends emojis and stickers you'd need Nitro for as links to their pictures"
CATEGORY = "Chat"
NATIVE = True
RESTART_NEEDED = False
RUN_LAST = True  # after TextReplace changes the text

FILE = oncord_native.DIR / "native-fake-nitro.txt"
MAX_LENGTH = 2000  # of a message without Nitro
SUPPRESS_EMBEDS = 1 << 2  # message flag: no previews, so a link would stay a link
EXTENSIONS = {1: "png", 2: "png", 4: "gif"}  # sticker format -> its picture (3 is Lottie)

SETTINGS = define_settings(
    NAME,
    {
        "emojiSize": {
            "type": "select",
            "label": "Emoji size",
            "description": "Width of an emoji's picture in pixels",
            "options": [("32", "32"), ("48", "48"), ("64", "64"), ("96", "96"), ("128", "128")],
            "default": "48",
        },
        "stickerSize": {
            "type": "select",
            "label": "Sticker size",
            "description": "Width of a sticker's picture in pixels",
            "options": [("80", "80"), ("160", "160"), ("320", "320")],
            "default": "160",
        },
        "showLinks": {
            "type": "bool",
            "label": "Show links as emojis",
            "description": "Shows links to emojis and stickers as the emoji or sticker",
            "default": True,
        },
    },
)

THREADS = re.compile(r"^/channels/(\d+)/(?:messages/\d+/)?threads$")
CHANNEL = re.compile(r"^/channels/(\d+)/")
EMOJI = r"<(?P<animated>a?):(?P<name>\w{2,32}):(?P<id>\d{15,21})>"
# what isn't an emoji comes first, so an emoji inside it isn't found
PIECES = re.compile(
    r"\\."  # an escaped character
    r"|(?<!`)(?P<ticks>`+)(?!`).+?(?<!`)(?P=ticks)(?!`)"  # code
    r"|(?P<link>\[(?:[^\[\]\n]|\[[^\[\]\n]*\])*\]\([^()\n]*\))"  # [text](address)
    r"|(?P<url>https?://[^\s<]+)"
    rf"|{EMOJI}",
    re.S,
)

NO_LINKS = "Links have no preview in this channel, so nothing was replaced."
TOO_LONG = "The message would be too long with links to the pictures, so nothing was replaced."
IN_LINK = "An emoji inside a link can't become a link itself, so nothing was replaced."
NO_PICTURE = "This sticker has no picture to link to, so it wasn't replaced."

_lock = threading.Lock()
_read = {"stamp": None, "known": None}


class Unchanged(Exception):
    """The message has to go out as it is. The text says why."""


class Known:
    """What native.c wrote down."""

    def __init__(self, text=""):
        self.emojis, self.stickers = {}, {}  # id -> (server, animated or format)
        self.places = {"emojis": {}, "stickers": {}}  # channel id -> (server or None, links, everywhere, animated)
        for line in text.splitlines(keepends=True)[1:]:  # the first is the pid
            if not line.endswith("\n"):
                break  # still being written
            kind, *rest = line.rstrip("\n").split("\t")
            if kind in ("emoji", "sticker") and len(rest) == 3 and all(x.isdigit() for x in rest):
                table = self.emojis if kind == "emoji" else self.stickers
                table[rest[0]] = (rest[1], int(rest[2]))
            elif kind in self.places and len(rest) >= 4 and rest[0].isdigit() and rest[1].isdigit():
                links = {"1": True, "0": False}.get(rest[2])
                server = None if rest[1] == "0" else rest[1]
                self.places[kind].pop(rest[0], None)  # so that the newest is last
                self.places[kind][rest[0]] = (server, links, rest[3] == "1", rest[4:] == ["1"])

    def place(self, kind, channel_id):
        """(server or None for a DM, links, everywhere, animated), or None. A thread has its channel's."""
        other = "stickers" if kind == "emojis" else "emojis"
        seen = oncord_guilds.channel(channel_id) or {}
        for cid in (channel_id, seen.get("parent_id")):
            here = self.places[kind].get(cid)
            if here:
                return here
            there = self.places[other].get(cid)
            if there:  # what the account may do is as in the channel before
                return (*there[:2], *self.account(kind))
        if seen.get("guild_id") or seen.get("type") in (1, 3):
            return (seen.get("guild_id"), None, *self.account(kind))
        return None

    def account(self, kind):
        """(everywhere, animated) as last seen."""
        last = list(self.places[kind].values())
        return last[-1][2:] if last else (False, False)


def known():
    """Nothing if Phoenix isn't running."""
    with _lock:
        try:
            st = FILE.stat()
            stamp = (st.st_mtime_ns, st.st_size, st.st_ino)
            if stamp != _read["stamp"]:
                _read.update(stamp=stamp, known=Known(FILE.read_text(encoding="utf-8", errors="replace")))
        except OSError:
            return Known()
        return _read["known"] if oncord_native._alive(FILE) else Known()


def emoji_url(emoji_id, name, animated):
    ending = "gif" if animated else "png"
    return f"https://cdn.discordapp.com/emojis/{emoji_id}.{ending}?size={SETTINGS.store.emojiSize}&name={name}"


def sticker_url(sticker_id, kind):
    return f"https://media.discordapp.net/stickers/{sticker_id}.{EXTENSIONS[kind]}?size={SETTINGS.store.stickerSize}"


def needs_link(emoji, place, notes):
    """emoji: a match of PIECES."""
    found = notes.emojis.get(emoji["id"])
    if not found or not place:
        return False
    server, _links, everywhere, animated = place
    return bool((emoji["animated"] and not animated) or (found[0] != server and not everywhere))


def swap_emojis(text, place, notes):
    """Also returns how many that were."""
    out, end, count = [], 0, 0
    for m in PIECES.finditer(text):
        if m["link"] and any(needs_link(e, place, notes) for e in re.finditer(EMOJI, m["link"])):
            raise Unchanged(IN_LINK)
        if not m["id"] or not needs_link(m, place, notes):
            continue
        url = emoji_url(m["id"], m["name"], bool(m["animated"]))
        alone = text.strip() == m[0]
        before = text[end : m.start()]
        # right after an address, the link would become part of it
        gap = " " if re.search(r"https?://\S+$", before) else ""
        out += [before, gap, url if alone else f"[{m['name']}]({url})"]
        end = m.end()
        count += 1
    return "".join(out) + text[end:], count


def swap_stickers(ids, place, notes):
    """The stickers that stay, and the addresses of the pictures of the others."""
    stay, urls = [], []
    for sid in map(str, ids):
        found = notes.stickers.get(sid)
        if not found or not place or place[2] or found[0] == place[0]:
            stay.append(sid)
        elif found[1] not in EXTENSIONS:
            raise Unchanged(NO_PICTURE)
        else:
            urls.append(sticker_url(sid, found[1]))
    return stay, urls


def rewrite(message, channel_id, notes):
    """The fields that change, or None. Raises Unchanged."""
    text = message.get("content") or ""
    ids = message.get("sticker_ids") or []
    if not isinstance(text, str) or not isinstance(ids, list):
        return None
    place = notes.place("emojis", channel_id)
    new, count = swap_emojis(text, place, notes)
    stay, urls = swap_stickers(ids, notes.place("stickers", channel_id), notes) if ids else ([], [])
    if not count and not urls:
        return None
    flags = message.get("flags")
    if (place and place[1] is False) or (isinstance(flags, int) and flags & SUPPRESS_EMBEDS):
        raise Unchanged(NO_LINKS)
    if urls:
        bare = len(urls) == 1 and not new.strip()
        links = urls if bare else [f"[sticker]({u})" for u in urls]
        new = "\n".join([new.rstrip()] * bool(new.strip()) + links)
    if len(new.encode("utf-16-le")) // 2 > MAX_LENGTH:
        raise Unchanged(TOO_LONG)
    changes = {"content": new}
    if urls:
        changes["sticker_ids"] = stay
    return changes


def on_request(req):
    body = outgoing_message(req)
    message = body
    if body is None and req.method == "POST" and THREADS.match(req.oncord_path):  # a forum post has its message inside
        body = json_body(req)
        message = body.get("message") if isinstance(body, dict) else None
    if not isinstance(message, dict) or not (message.get("content") or message.get("sticker_ids")):
        return
    try:
        changes = rewrite(message, CHANNEL.match(req.oncord_path)[1], known())
    except Unchanged as why:
        notify(str(why))
        return
    if not changes:
        return
    message.update(changes)
    if message.get("sticker_ids") == []:
        del message["sticker_ids"]
    set_json_body(req, body)
    log_line(f"{NAME}: sent links instead of what needs Nitro")


# native.links.h has the same rules (fnl_read)
PICTURE = re.compile(
    r"https://(?:cdn\.discordapp\.com|media\.discordapp\.net)/(?P<kind>emojis|stickers)/(?P<id>[1-9]\d{16,18})"
    r"\.(?P<ending>png|gif|webp|jpe?g|avif)(?:\?(?P<more>\S*))?",
    re.A,
)
LINK = re.compile(r"\[(?P<text>.*)\]\(<?(?P<url>[^\s<>]*).*\)", re.S)
PREVIEWS = ("image", "gifv")  # embed types of a link to a picture
GIF, PNG = 4, 1  # sticker formats

STICKERS = chat_rows.ChatFile("fake-nitro-stickers")  # the ids whose links aren't drawn: the message shows the sticker
_given = Recent(2000)  # message id -> the stickers it got when Phoenix first saw it: later it takes none


def shown_links(text):
    """{(emojis or stickers, id): (its address as a match, the link's text)} for what native.links.h draws."""
    found = {}
    for m in PIECES.finditer(text):
        words = ""
        if m["link"]:
            link = LINK.fullmatch(m["link"])
            words, url = link["text"], link["url"]
            if "://" in words:  # Discord makes no link of that
                continue
        elif m["url"] and not text.endswith("](", 0, m.start()):  # what is left of \[name](address)
            url = m["url"].rstrip(".,:;!?\"')]>|*_~")
        else:
            continue
        p = PICTURE.fullmatch(url)
        if p and (p["kind"] == "stickers" or " " not in words):
            found.setdefault((p["kind"], p["id"]), (p, words))
    return found


def as_sticker(picture, words):
    name = re.search(r"(?:^|&)name=([^&]+)", picture["more"] or "")
    name = " ".join(re.findall(r"[\w-]+", unquote_plus(name[1]) if name else words))[:30]
    return {"id": picture["id"], "name": name or "sticker", "format_type": GIF if picture["ending"] == "gif" else PNG}


def preview_of(embed):
    """As a key of shown_links()."""
    if not isinstance(embed, dict) or embed.get("type") not in PREVIEWS:
        return None
    p = PICTURE.fullmatch(str(embed.get("url")))
    return p and (p["kind"], p["id"])


def show(msg, update):
    """Gives a message its stickers and takes the previews of its shown links away, also in what it forwards. True if
    that changed it."""
    parts = [msg] + [(s or {}).get("message") for s in msg.get("message_snapshots") or []]
    parts = [(m, shown_links(m["content"])) for m in parts if isinstance(m, dict) and isinstance(m.get("content"), str)]
    parts = [(m, links) for m, links in parts if links]
    if not parts:
        return False
    changed = wrote = False
    given = _given.get(msg["id"], set()) if update else set()
    for m, links in [] if update else parts:
        has = m.get("sticker_items") or []
        given |= {s["id"] for s in has}
        new = [as_sticker(*link) for (kind, i), link in links.items() if kind == "stickers" and i not in given]
        if new:
            m["sticker_items"] = has + new
            given |= {s["id"] for s in new}
            changed = True
    if given:
        _given[msg["id"]] = given
    for m, links in parts:
        embeds = m.get("embeds") or []
        previews = {preview_of(e) for e in embeds}
        for kind, i in links:
            # a sticker that came with an edit is shown by its preview
            if kind == "stickers" and (i in given or (kind, i) in previews):
                wrote |= STICKERS.set(i, "1")
        gone = {k for k in links if k[0] == "emojis" or k[1] in given}
        if previews & gone:
            m["embeds"] = [e for e in embeds if preview_of(e) not in gone]
            changed = True
    if wrote:
        STICKERS.write()  # before Phoenix has the message
    return changed


def show_links(data, update=False):
    if not SETTINGS.store.showLinks or not oncord_native.plugin_active("fake-nitro"):
        return False
    return walk(data, lambda d: is_message(d) and show(d, update))


EVENTS = ("MESSAGE_CREATE", "MESSAGE_UPDATE")


def on_dispatch(event, data):
    return event in EVENTS and show_links(data, event == "MESSAGE_UPDATE")


on_resend = on_dispatch


def on_response(req, data):
    # Phoenix builds the text of search results elsewhere: there links stay links, with their previews
    if MESSAGE_LISTS.match(req.oncord_path) and not req.oncord_path.endswith("/search"):
        return show_links(data)
    if EDIT_MESSAGE.match(req.oncord_path):
        return show_links(data, req.method == "PATCH")
    return False
