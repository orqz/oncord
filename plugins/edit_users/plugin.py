# SPDX-License-Identifier: GPL-3.0-or-later

import hashlib
import json
import re
from pathlib import Path

from mitmproxy import http

from oncord_api import (
    MEMBER_PATH,
    config,
    copy_text,
    download,
    drop_ours,
    my_id,
    notify,
    save_config,
    someone_else,
    user_id_in,
    user_menu,
    walk,
)
from plugin_settings import PluginSettings

NAME = "EditUsers"
DESCRIPTION = "Gives other people names that only you see"
CATEGORY = "Profiles"
ENABLED_BY_DEFAULT = False
SETUP = "write names in its settings"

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
SERVER_LOOK = {
    "nick": ("username", ("DisableNicks",), "PreferServerNicks"),
    "avatar": ("avatarUrl", ("DisableServerAvatars", "UseDefaultAvatar"), "KeepServerAvatar"),
    "banner": ("bannerUrl", ("DisableServerBanners",), "KeepServerBanner"),
}
FIELDS = (
    "username",
    "usernameColor",
    "avatarUrl",
    "bannerUrl",
    "bannerColor",
    "pronouns",
    "decoration",
    "profileEffect",
    "nameplate",
    "profileFrame",
    "tag",
)
COSMETICS = ("decoration", "profileEffect", "nameplate", "profileFrame")
TAGS = {
    "": "Default",
    "BOT": "App",
    "OFFICIAL": "Official",
    "SERVER": "Server",
    "ORIGINAL_POSTER": "Original Poster",
    "NONE": "Hide tag",
}
HEX = re.compile(r"^#?([0-9a-fA-F]{6})$")
CDN = re.compile(r"^/(avatars|banners)/(\d+)/(a_)?([0-9a-f]{32})\.\w+$")
MAX_IMAGE = 10 * 1024 * 1024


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
            new = read_names(str(value or ""))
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


user_menu(NAME, "copy", "Copy ID for a New Name", copy_id, icon="Copy")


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


def fix_user(d, o):
    hit = False
    if o.get("username"):
        hit |= put(d, "global_name", o["username"])
    if flag(o, "UseDefaultAvatar"):
        hit |= put(d, "avatar", None)
    elif o.get("avatarUrl"):
        hit |= put(d, "avatar", image_hash(o["avatarUrl"]))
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


def fix_member(d, o):
    """A server member (GUILD_MEMBER_*, member lists, a message's member)."""
    hit = False
    for field in SERVER_LOOK:
        if not d.get(field) or not server_look_stays(o, field):
            # a hidden avatar or banner uncovers the user's own, which fix_user changes
            hit |= put(d, field, (o.get("username") or None) if field == "nick" else None)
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
        hit |= fix_member(d, table[uid])
    if uid in table and ("user_profile" in d or "guild_member_profile" in d):
        hit |= fix_profile(d, table[uid])
    author = d.get("author")
    if isinstance(author, dict) and author.get("id") in table:  # a message
        o = table[author["id"]]
        hit |= fix_author(d, o)
        member = d.get("member")
        if isinstance(member, dict) and not isinstance(member.get("user"), dict):
            hit |= fix_member(member, o)  # a message's member has no user
    return hit


def apply(data):
    table = {uid: o for uid, o in users().items() if someone_else(uid)}
    return bool(table) and walk(data, lambda d: rewrite(d, table))


def on_request(req):
    """You save someone's nickname: the box may have been filled with our name."""
    m = MEMBER_PATH.match(req.oncord_path)
    name = users().get(m.group(1), {}).get("username") if m and req.method == "PATCH" else None
    if name:
        drop_ours(req, {"nick": (name,)})


def on_dispatch(event, data):
    return apply(data)


on_resend = on_dispatch  # messages other plugins send again


def on_response(req, data):
    if req.oncord_path == "/users/@me":  # your account settings
        return False
    return apply(data)


images = {}


def sniff(raw):
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if raw[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if raw[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    if raw[4:12] in (b"ftypavif", b"ftypavis"):
        return "image/avif"
    return None


def read_image(url):
    if url.startswith(("http://", "https://")):
        return download(url, agent="Mozilla/5.0", limit=MAX_IMAGE + 1)
    return Path(url.removeprefix("file://")).expanduser().read_bytes()


def fetch(url):
    if url not in images:
        try:
            raw = read_image(url)
        except Exception:
            return None
        kind = sniff(raw)
        if not kind or len(raw) > MAX_IMAGE:
            return None
        images[url] = (raw, kind)
    return images[url]


def on_cdn(req):
    m = CDN.match(req.path.split("?")[0])
    if not m:
        return None
    o = users().get(m.group(2)) or {}
    url = o.get("avatarUrl" if m.group(1) == "avatars" else "bannerUrl")
    if not url or fake_hash(url) != m.group(4):
        return None
    got = fetch(url)
    if not got:
        return None
    return http.Response.make(200, got[0], {"content-type": got[1], "cache-control": "public, max-age=86400"})


def field_of(word):
    return next((f for f in FIELDS + tuple(FLAGS) if f.lower() == word.lower()), None)


def parse(field, value):
    value = value.strip()
    if field in FLAGS:
        s = value.lower()
        if s in ("1", "on", "true", "yes"):
            return True
        if s in ("0", "off", "false", "no"):
            return False
        raise ValueError("on or off")
    if field in ("usernameColor", "bannerColor"):
        m = HEX.match(value)
        if not m:
            raise ValueError("a hex colour like `ff8800`")
        return m.group(1).lower()
    if field == "tag":
        v = value.upper().replace(" ", "_")
        for key, label in TAGS.items():
            if key and v in (key, label.upper().replace(" ", "_")):
                return key
        raise ValueError(", ".join(f"`{k}`" for k in TAGS if k))
    if field in COSMETICS and value.startswith("{"):
        try:
            obj = json.loads(value)
        except ValueError:
            obj = None
        if not isinstance(obj, dict) or not obj.get("skuId"):
            raise ValueError('a SKU id or JSON like {"skuId": "...", "asset": "..."}')
        return obj
    if (
        field in ("avatarUrl", "bannerUrl")
        and not value.startswith(("http://", "https://", "file://", "/", "~"))
        and not Path(value).is_absolute()
    ):
        raise ValueError("an image URL (https://...) or a file path")
    return value


def describe(uid, o):
    lines = [f"<@{uid}>:"]
    for f in FIELDS:
        v = o.get(f)
        if v:
            lines.append(f"`{f}` = " + (TAGS[v] if f == "tag" else json.dumps(v) if isinstance(v, dict) else v))
    on = [n for n in FLAGS if flag(o, n)]
    if on:
        lines.append("flags: " + ", ".join(f"`{n}`" for n in on))
    return "\n".join(lines) if len(lines) > 1 else f"<@{uid}> has nothing set."


def set_field(table, uid, field, v):
    o = table.setdefault(uid, {})
    if field in FLAGS:
        bits = int(o.get("flags") or 0)
        o["flags"] = bits | FLAGS[field] if v else bits & ~FLAGS[field]
    elif v in ("", None):
        o.pop(field, None)
    else:
        o[field] = v
    save(table)


def on_command(args):
    words = args.split(maxsplit=3)
    cmd = words[0].lower() if words else ""
    table = users()
    uid = user_id_in(words[1].strip()) if len(words) >= 2 else None
    if cmd == "list":
        if not table:
            return "Nobody edited yet: `editusers set <@id> <name>`"
        return "\n".join(
            "<@{}> → {}".format(i, o.get("username") or ", ".join(k for k in o if o[k])) for i, o in table.items()
        )
    if cmd == "show" and uid:
        return describe(uid, table.get(uid, {}))
    if cmd == "set" and uid and uid == str(my_id()):
        return "That's you. EditUsers only changes other people, so nothing here can end up in your real profile."
    if cmd == "set" and uid and len(words) >= 3:
        field = field_of(words[2]) if len(words) == 4 else None
        if field is None:
            field, value = "username", args.split(maxsplit=2)[2]
        else:
            value = words[3]
        try:
            v = parse(field, value)
        except ValueError as e:
            return f"`{field}` must be {e}."
        set_field(table, uid, field, v)
        if field == "username":
            return f"<@{uid}> is now **{v}** (for you)."
        shown = (
            ("on" if v else "off")
            if field in FLAGS
            else TAGS[v]
            if field == "tag"
            else (json.dumps(v) if isinstance(v, dict) else v)
        )
        return f"<@{uid}> `{field}` is now **{shown}** (for you)."
    if cmd == "clear" and uid and len(words) >= 3 and field_of(words[2]):
        field = field_of(words[2])
        set_field(table, uid, field, False if field in FLAGS else "")
        return f"<@{uid}> `{field}` is back to normal."
    if cmd == "remove" and uid:
        if table.pop(uid, None) is None:
            return "That person isn't edited."
        save(table)
        return "Removed. Their real name comes back as Discord sends them again."
    if cmd in ("set", "remove", "clear", "show"):
        return (
            "Use `editusers set <@id> <name>`, `editusers set <@id> <field> <value>`, "
            "`editusers clear <@id> <field>`, `editusers show <@id>` or `editusers remove <@id>`. Fields: "
            + ", ".join(f"`{f}`" for f in FIELDS + tuple(FLAGS))
        )
    return None
