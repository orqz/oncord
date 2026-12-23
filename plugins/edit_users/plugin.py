# SPDX-License-Identifier: GPL-3.0-or-later
"""Changes how other people look, only for you.

The config has one override per person under `users`. The window (native.c) and the Names setting write `username`,
`avatarUrl` and `usernameColor`; the other fields come from older versions and still apply. A custom avatar or banner
gets a made-up image hash, and on_cdn answers for it. The name colour is only in chat headers, through
native-edit-users.txt (message or person id -> colour).

Phoenix fills its editors from the same data, so an override could be saved as real: your own account is never changed,
and overrides are taken out of a nickname you save for someone.
"""

import hashlib
import json
import re
import time
from pathlib import Path

import chat_rows
import oncord_native
from discord_users import fetch_profile
from oncord_api import (
    CDN,
    MEMBER_PATH,
    Recent,
    config,
    copy_text,
    default_avatar,
    drop_ours,
    known_user,
    my_id,
    notify,
    save_config,
    send_event,
    someone_else,
    user_menu,
    walk,
)
from pictures import Pictures, fetch
from plugin_settings import PluginSettings, read_colour

NAME = "EditUsers"
DESCRIPTION = "Gives other people a name, picture and colour that only you see"
CATEGORY = "Profiles"
HOW = "Right-click a person, then oncord"
NATIVE = True
PARTLY_NATIVE = True

# Saved as one number, a bit each: new ones go at the end.
FLAGS = {
    name: 1 << bit
    for bit, name in enumerate(
        (
            "PreferServerNicks",
            "DisableNicks",
            "KeepServerAvatar",
            "DisableServerAvatars",
            "KeepServerBanner",
            "DisableServerBanners",
            "OverrideRoleColor",
            "UseDefaultAvatar",
        )
    )
}
# what a server member can have of their own: (your replacement, flags that always hide it, flag that keeps
# it)
SERVER_LOOK = {
    "nick": ("username", ("DisableNicks",), "PreferServerNicks"),
    "avatar": ("avatarUrl", ("DisableServerAvatars", "UseDefaultAvatar"), "KeepServerAvatar"),
    "banner": ("bannerUrl", ("DisableServerBanners",), "KeepServerBanner"),
}
IMAGE_PATH = re.compile(r"^/(avatars|banners)/(\d+)/(a_)?([0-9a-f]{32})\.\w+$")
SERVER_AVATAR = re.compile(r"^/guilds/\d+/users/(\d+)/(avatars/)")  # a server's own, then the hash


def users():
    """user id -> override. The old config ("names": id -> name) counts as `username`."""
    cfg = config(NAME)
    raw = cfg.get("users") if isinstance(cfg.get("users"), dict) else {}
    table = {k: dict(v) for k, v in raw.items() if isinstance(v, dict)}
    old = cfg.get("names")
    if isinstance(old, dict):
        for uid, name in old.items():
            table.setdefault(uid, {}).setdefault("username", name)
    return table


def save(table):
    cfg = config(NAME)
    cfg.pop("names", None)
    cfg["users"] = {k: v for k, v in table.items() if any(v.values())}
    save_config(NAME, cfg)


NEXT_NAME = re.compile(r";\s*(?=(?:<@!?)?\d+>?\s*=)")  # a name may have a ";" in it
ONE_NAME = re.compile(r"(?:<@!?)?(\d+)>?\s*=(.*)", re.S)


def names_text():
    """Without an old override of yourself, which does nothing."""
    return "; ".join(
        f"{uid} = {o['username']}" for uid, o in users().items() if o.get("username") and uid != str(my_id())
    )


def read_names(text):
    """{user id: name}; ValueError says which part can't be read."""
    out = {}
    for part in NEXT_NAME.split(text.strip().lstrip("; ")):
        part = part.strip("; \t\r\n")
        if not part:
            continue
        m = ONE_NAME.fullmatch(part)
        if not m:
            raise ValueError(f'"{part[:40]}" isn\'t written as ID = name')
        if m[1] == str(my_id()):
            raise ValueError("that's your own ID, and only other people can get a name")
        out[m[1]] = " ".join(m[2].split())
    return {uid: name for uid, name in out.items() if name}


class NameSettings(PluginSettings):
    """nameList isn't stored: it's read from the overrides and written to them."""

    def get(self, key):
        return names_text() if key == "nameList" else super().get(key)

    def set(self, key, value):
        if key != "nameList":
            return super().set(key, value)
        try:
            new = read_names(value)
        except ValueError as e:
            notify(f"Your names weren't changed: {e}.")
            raise
        shown, table = read_names(names_text()), users()
        for uid in {**shown, **new}:
            if new.get(uid) == shown.get(uid):
                continue
            if uid in new:
                table.setdefault(uid, {})["username"] = new[uid]
            else:
                table[uid].pop("username", None)
        save(table)
        return self.get(key)


SETTINGS = NameSettings(
    NAME,
    {
        "nameList": {
            "type": "string",
            "label": "Names",
            "description": "Written as ID = name, separated by semicolons, with the ID from a person's menu",
            "default": "",
        },
    },
)


def copy_id(uid, _gid):
    if not someone_else(uid):
        return "Only other people can get a name."
    start = "; " if names_text() else ""
    if not copy_text(f"{start}{uid} = "):
        return "Couldn't reach the clipboard."
    return "Copied the ID. Paste it at the end of Names in Edit Users' settings, and write the name after it."


def not_you(uid):
    return uid != str(my_id())


user_menu(NAME, "copy", "Copy ID for a New Name", copy_id, when=not_you, shown_unknown=True)


# the window

FILE = chat_rows.ChatFile("edit-users")
SEP = "\x1f"
CONTROL = re.compile(r"[\x00-\x1f\x7f]+")


def picture_of(uid, o):
    """The address of their small picture now, yours if they have one."""
    h = image_hash(o["avatarUrl"]) if o.get("avatarUrl") else (known_user(uid) or {}).get("avatar")
    return f"{CDN}/avatars/{uid}/{h}.webp?size=80" if h else ""


def open_window(uid, gid):
    if not someone_else(uid):
        return "Only other people can be changed."
    if not oncord_native.plugin_active("dialog"):
        return "The window can't open in this Discord. Names still work in Edit Users' settings."
    o, user = users().get(uid) or {}, known_user(uid) or {}
    with chat_rows.lock:
        for key, value in {
            "id": uid,
            "who": user.get("global_name") or user.get("username") or "This person",
            "face": picture_of(uid, o),
            "name": o.get("username"),
            "picture": o.get("avatarUrl"),
            "colour": "#" + name_colour(o) if name_colour(o) else "",
            "open": time.time_ns(),
        }.items():
            FILE.option(key, CONTROL.sub(" ", str(value or "")))
        FILE.write()
    if gid and "avatar" not in members.get((str(gid), uid), {}):  # as opening their profile does
        note_profile(fetch_profile(uid, gid)[1], gid)
    return None


user_menu(NAME, "edit", "Edit Name and Picture", open_window, when=not_you, shown_unknown=True)


def on_command(args):
    """The window's buttons: "save <id>", then the name, picture and colour, or "reset <id>"."""
    what, _, rest = args.partition(" ")
    uid, *texts = rest.split(SEP)
    if not someone_else(uid):
        return
    table = users()
    if what == "reset":
        table.pop(uid, None)
    elif what == "save" and len(texts) == 3:
        name, picture, colour = (t.strip() for t in texts)
        o = table.setdefault(uid, {})
        o["username"] = " ".join(name.split())
        try:
            o["usernameColor"] = read_colour(colour) if colour else ""
        except ValueError:
            notify(f'"{colour[:20]}" isn\'t a colour such as #ff8800, so their name keeps the one it had.')
        if picture and not picture.startswith(("http://", "https://")) and not local_file(picture).is_file():
            notify(f"There is no picture at {picture[:80]}, so theirs wasn't changed.")
        else:
            o["avatarUrl"] = picture
        table[uid] = {k: v for k, v in o.items() if v}
    else:
        return
    save(table)
    redo()
    show_again(uid)


# (server, person) -> the member as Discord sent it, so that a change can be shown and undone at once
members = Recent(2000)
SHOWN_AGAIN = 100  # messages


def note_member(guild, user, member):
    uid = (user or {}).get("id")
    if guild and uid and isinstance(member, dict) and isinstance(member.get("roles"), list):
        key = (str(guild), str(uid))
        seen = {k: v for k, v in member.items() if k not in ("user", "user_id", "presence", "guild_id")}
        members[key] = {**(members.get(key) or {}), **json.loads(json.dumps(seen))}


def note_all(guild, found):
    for m in found or []:
        if isinstance(m, dict):
            note_member(guild, m.get("user") or {"id": m.get("user_id")}, m)


def note_profile(d, guild=None):
    """The answer to GET /users/<id>/profile."""
    if isinstance(d, dict) and isinstance(d.get("guild_member"), dict):
        guild = guild or (d.get("guild_member_profile") or {}).get("guild_id")
        note_member(guild, d.get("user"), d["guild_member"])


def note_members(event, d):
    """Before anything is changed in it. Phoenix keeps every member it is sent, and one we didn't note
    would keep their server picture until a restart."""
    if not isinstance(d, dict):
        return
    guild = d.get("guild_id")
    if event in chat_rows.MESSAGES:
        note_member(guild, d.get("author"), d.get("member"))
        for u in d.get("mentions") or []:
            note_member(guild, u, u.get("member"))
    elif event in ("GUILD_MEMBER_ADD", "GUILD_MEMBER_UPDATE"):
        note_all(guild, [d])
    elif event == "GUILD_MEMBER_REMOVE":
        members.pop((str(guild), str((d.get("user") or {}).get("id"))), None)
    elif event == "GUILD_MEMBER_LIST_UPDATE":
        for op in d.get("ops") or []:
            note_all(guild, [i.get("member") for i in (op.get("items") or []) + [op.get("item") or {}]])
    elif event == "GUILD_CREATE":
        note_all(d.get("id"), d.get("members"))
    elif event in ("READY", "READY_SUPPLEMENTAL"):
        guilds = [g for g in d.get("guilds") or [] if isinstance(g, dict)]
        for g in guilds:
            note_all(g.get("id"), g.get("members"))
        for g, found in zip(guilds, d.get("merged_members") or [], strict=False):  # friends, and people in voice
            note_all(g.get("id"), found)
    else:  # GUILD_MEMBERS_CHUNK, VOICE_STATE_UPDATE, TYPING_START, THREAD_MEMBERS_UPDATE
        note_all(guild, d.get("members") if isinstance(d.get("members"), list) else None)
        note_all(guild, [d.get("member")])
        note_all(guild, [m.get("member") for m in d.get("added_members") or [] if isinstance(m, dict)])


def show_again(uid):
    """Phoenix gets the person's messages and server profiles again, so that the change shows right away."""
    user = known_user(uid)
    if not user:
        return
    with chat_rows.lock:
        theirs = [
            m for m in chat_rows.MODEL.messages.values() if m.author == uid and m.channel in chat_rows.MODEL.opened
        ]
    for (guild, who), member in list(members.items()):
        if who == uid:
            update = {"nick": None, **json.loads(json.dumps(member)), "guild_id": guild, "user": dict(user)}
            apply(update)
            send_event("GUILD_MEMBER_UPDATE", update)
    for m in theirs[-SHOWN_AGAIN:]:
        update = {"id": m.id, "channel_id": m.channel, "author": dict(user)}
        if m.guild:
            update["guild_id"] = m.guild
        send_event("MESSAGE_UPDATE", update)


def people(table):
    """The colours under the persons' own ids too, last: the oldest lines of a full file go."""
    for uid, o in table.items():
        if someone_else(uid):
            FILE.set(uid, name_colour(o))


def redo():
    """The colour of every known message again."""
    table = users()
    with chat_rows.lock:
        FILE.clear()
        for m in list(chat_rows.MODEL.messages.values()):
            FILE.set(m.id, colour_of(m, table))
        people(table)
        FILE.write()


def name_colour(o):
    """Their name's colour as "rrggbb", or None. An older version may have saved anything."""
    try:
        return read_colour(str(o["usernameColor"])) if o.get("usernameColor") else None
    except ValueError:
        return None


def colour_of(m, table):
    return name_colour(table.get(m.author) or {}) if someone_else(m.author) else None


def colour(messages):
    table = users()
    if any([FILE.set(m.id, colour_of(m, table)) for m in messages]):
        people(table)
        FILE.write()


def flag(o, name):
    return bool(int(o.get("flags") or 0) & FLAGS[name])


def server_look_stays(o, field):
    """Whether someone's own nick, avatar or banner in a server still shows."""
    yours, hiding, keeping = SERVER_LOOK[field]
    if any(flag(o, name) for name in hiding):
        return False
    return flag(o, keeping) or not o.get(yours)


def fake_hash(url):
    return hashlib.md5(url.encode()).hexdigest()


def image_hash(url):
    """The made-up image hash for a URL ("a_..." for a GIF, so it animates)."""
    h = fake_hash(url)
    return "a_" + h if url.lower().split("?")[0].endswith(".gif") else h


def put(d, key, value):
    if d.get(key) == value:
        return False
    d[key] = value
    return True


# Phoenix shows the picture a bot had when its message was loaded, unless it has one for the server. So a chosen one is
# sent as their server picture too. Taking it away again isn't enough for messages loaded with the chosen one: a bot
# in here gets its own picture as its server picture then, until Discord restarts.
changed_bots = set()
NO_PICTURE = fake_hash("the picture of someone without one")


def is_bot(uid):
    return bool((known_user(uid) or {}).get("bot"))


def own_picture(uid):
    return (known_user(uid) or {}).get("avatar") or NO_PICTURE


def fix_user(d, o):
    hit = False
    if o.get("username"):
        hit |= put(d, "global_name", o["username"])
    if flag(o, "UseDefaultAvatar"):
        hit |= put(d, "avatar", None)
    elif o.get("avatarUrl"):
        hit |= put(d, "avatar", image_hash(o["avatarUrl"]))
        if is_bot(d["id"]):
            changed_bots.add(d["id"])
    if o.get("bannerUrl") and "banner" in d:
        hit |= put(d, "banner", image_hash(o["bannerUrl"]))
    if o.get("bannerColor"):
        hit |= put(d, "accent_color", int(o["bannerColor"], 16))
        if "banner_color" in d:
            hit |= put(d, "banner_color", "#" + o["bannerColor"])
    deco = o.get("decoration")
    if isinstance(deco, str) and deco:  # older overrides: just the asset hash
        hit |= put(d, "avatar_decoration_data", {"asset": deco, "sku_id": None, "expires_at": None})
    elif isinstance(deco, dict) and deco.get("asset"):
        hit |= put(
            d, "avatar_decoration_data", {"asset": deco["asset"], "sku_id": deco.get("skuId"), "expires_at": None}
        )
    plate = o.get("nameplate")
    if isinstance(plate, dict) and plate.get("asset"):  # useless without an asset
        col = dict(d.get("collectibles") or {})
        col["nameplate"] = {
            "sku_id": plate.get("skuId"),
            "asset": plate["asset"],
            "label": plate.get("label", ""),
            "palette": plate.get("palette"),
            "expires_at": None,
        }
        hit |= put(d, "collectibles", col)
    return hit


def fix_member(d, o, uid):
    """A server member (GUILD_MEMBER_*, member lists, a message's member)."""
    hit = False
    mine = {"nick": o.get("username") or None}
    if not flag(o, "UseDefaultAvatar") and is_bot(uid):
        if o.get("avatarUrl"):
            mine["avatar"] = image_hash(o["avatarUrl"])
        elif uid in changed_bots:
            mine["avatar"] = own_picture(uid)
    for field in SERVER_LOOK:
        if not d.get(field) or not server_look_stays(o, field):
            # a hidden avatar or banner uncovers the user's own, which fix_user changes
            hit |= put(d, field, mine.get(field))
    return hit


def fix_profile(d, o):
    """The answer to GET /users/<id>/profile."""
    hit = False
    up = d.get("user_profile") if isinstance(d.get("user_profile"), dict) else None
    gp = d.get("guild_member_profile") if isinstance(d.get("guild_member_profile"), dict) else None
    if o.get("pronouns"):
        for p in (up, gp):
            if p is not None:
                hit |= put(p, "pronouns", o["pronouns"])
    if o.get("bannerColor"):
        color = int(o["bannerColor"], 16)
        for p in (up, gp):
            if p is not None:
                hit |= put(p, "accent_color", color)
                if p.get("theme_colors"):
                    hit |= put(p, "theme_colors", [color] + list(p["theme_colors"][1:]))
    effect = o.get("profileEffect")
    if isinstance(effect, dict):
        effect = effect.get("skuId")
    if effect and up is not None:
        hit |= put(up, "profile_effect", {"id": effect, "sku_id": effect, "expires_at": None})
    if gp is not None and gp.get("banner") and not server_look_stays(o, "banner"):
        hit |= put(gp, "banner", None)
    if o.get("bannerUrl") and not (gp and gp.get("banner")):
        for p in (up, d.get("user") if isinstance(d.get("user"), dict) else None):
            if p is not None:
                hit |= put(p, "banner", image_hash(o["bannerUrl"]))
    return hit


def fix_author(m, o):
    """A message's author: the message tag."""
    tag = o.get("tag")
    if tag == "BOT":
        return put(m["author"], "bot", True)
    if tag == "NONE" and m["author"].get("bot"):
        return put(m["author"], "bot", False)
    return False


def rewrite(d, table):
    hit = False
    if "username" in d and d.get("id") in table:  # a user
        hit |= fix_user(d, table[d["id"]])
    user = d.get("user")
    uid = user.get("id") if isinstance(user, dict) else d.get("user_id")
    if uid in table and "roles" in d:  # a server member
        hit |= fix_member(d, table[uid], uid)
    if uid in table and ("user_profile" in d or "guild_member_profile" in d):
        hit |= fix_profile(d, table[uid])
    author = d.get("author")
    if isinstance(author, dict) and author.get("id") in table:  # a message
        o = table[author["id"]]
        hit |= fix_author(d, o)
        member = d.get("member")
        if isinstance(member, dict) and not isinstance(member.get("user"), dict):
            hit |= fix_member(member, o, author["id"])  # a message's member has no user
    return hit


def apply(data):
    table = dict.fromkeys(changed_bots, {}) | {uid: o for uid, o in users().items() if someone_else(uid)}
    return bool(table) and walk(data, lambda d: rewrite(d, table))


def on_request(req):
    """You save someone's nickname: the box may have been filled with our name."""
    m = MEMBER_PATH.match(req.oncord_path)
    name = users().get(m.group(1), {}).get("username") if m and req.method == "PATCH" else None
    if name:
        drop_ours(req, {"nick": (name,)})


def on_dispatch(event, data):
    note_members(event, data)
    if event == "READY":  # who you are is known now
        with chat_rows.lock:
            people(users())
            FILE.write()
    m = chat_rows.MODEL.on_dispatch(event, data)
    if m:
        colour([m])
    return apply(data)


def on_resend(event, data):  # messages sent again, also by other plugins
    return apply(data)


def on_response(req, data):
    colour(chat_rows.MODEL.on_response(req, data))
    note_profile(data)
    if req.oncord_path == "/users/@me":  # your account settings
        return False
    return apply(data)


pictures = Pictures(keep=64)


def local_file(url):
    return Path(url.removeprefix("file://")).expanduser()


def read_image(url):
    if url.startswith(("http://", "https://")):
        return fetch(url, agent="Mozilla/5.0")
    return local_file(url).read_bytes()


def on_cdn(req):
    path = SERVER_AVATAR.sub(r"/\2\1/", req.path)
    m = IMAGE_PATH.match(path.split("?")[0])
    if not m:
        return None
    if path != req.path and m.group(2) in changed_bots and own_picture(m.group(2)) == (m.group(3) or "") + m.group(4):
        # Discord has it under another address
        none = own_picture(m.group(2)) == NO_PICTURE
        req.path = default_avatar(m.group(2)).removeprefix(CDN) if none else path
        return None
    o = users().get(m.group(2)) or {}
    url = o.get("avatarUrl" if m.group(1) == "avatars" else "bannerUrl")
    if not url or fake_hash(url) != m.group(4):
        return None
    return pictures.answer(url, read_image)
