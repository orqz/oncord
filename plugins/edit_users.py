import hashlib
import json
import re
import urllib.request
from pathlib import Path

from mitmproxy import http

from oncord_api import config, save_config, walk

NAME = "EditUsers"
DESCRIPTION = "Customize how users appear in your Discord client."
ENABLED_BY_DEFAULT = False
ID = re.compile(r"^<@!?(\d+)>$|^(\d+)$")

FLAGS = {
    "PreferServerNicks": 1 << 0,
    "DisableNicks": 1 << 1,
    "KeepServerAvatar": 1 << 2,
    "DisableServerAvatars": 1 << 3,
    "KeepServerBanner": 1 << 4,
    "DisableServerBanners": 1 << 5,
    "OverrideRoleColor": 1 << 6,
    "UseDefaultAvatar": 1 << 7,
}
FIELDS = ("username", "usernameColor", "avatarUrl", "bannerUrl", "bannerColor", "pronouns",
          "decoration", "profileEffect", "nameplate", "profileFrame", "tag")
COSMETICS = ("decoration", "profileEffect", "nameplate", "profileFrame")
TAGS = {"": "Default", "BOT": "App", "OFFICIAL": "Official", "SERVER": "Server",
        "ORIGINAL_POSTER": "Original Poster", "NONE": "Hide tag"}
HEX = re.compile(r"^#?([0-9a-fA-F]{6})$")
CDN = re.compile(r"^/(avatars|banners)/(\d+)/(a_)?([0-9a-f]{32})\.\w+$")
MAX_IMAGE = 10 * 1024 * 1024


def users():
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


def flag(o, name):
    return bool(int(o.get("flags") or 0) & FLAGS[name])


def get_name(o, nick):
    username = o.get("username") or None
    if flag(o, "DisableNicks"):
        return username
    if flag(o, "PreferServerNicks") and nick:
        return nick
    return username or nick or None


def fake_hash(url):
    return hashlib.md5(url.encode()).hexdigest()


def image_hash(url):
    """The made-up image hash for a URL ("a_..." for a GIF, so it animates)."""
    h = fake_hash(url)
    return "a_" + h if url.lower().split("?")[0].endswith(".gif") else h


def use_guild_avatar(o):
    return (not flag(o, "DisableServerAvatars") and not flag(o, "UseDefaultAvatar")
            and (flag(o, "KeepServerAvatar") or not o.get("avatarUrl")))


def cosmetic(value):
    if not value:
        return None
    return {"skuId": value} if isinstance(value, str) else value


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
    if isinstance(deco, str) and deco:            # older overrides: just the asset hash
        hit |= put(d, "avatar_decoration_data", {"asset": deco, "sku_id": None, "expires_at": None})
    elif isinstance(deco, dict) and deco.get("asset"):
        hit |= put(d, "avatar_decoration_data", {"asset": deco["asset"], "sku_id": deco.get("skuId"),
                                                 "expires_at": None})
    plate = o.get("nameplate")
    if isinstance(plate, dict) and plate.get("asset"):
        col = dict(d.get("collectibles") or {})
        col["nameplate"] = {"sku_id": plate.get("skuId"), "asset": plate["asset"], "label": plate.get("label", ""),
                            "palette": plate.get("palette"), "expires_at": None}
        hit |= put(d, "collectibles", col)
    return hit


def fix_member(d, o):
    """A server member (GUILD_MEMBER_*, member lists, a message's member)."""
    hit = False
    if "nick" in d or o.get("username") or flag(o, "DisableNicks"):
        hit |= put(d, "nick", get_name(o, d.get("nick")))
    if d.get("avatar") and not use_guild_avatar(o):
        hit |= put(d, "avatar", None)
    if d.get("banner") and (flag(o, "DisableServerBanners")
                            or (o.get("bannerUrl") and not flag(o, "KeepServerBanner"))):
        hit |= put(d, "banner", None)
    return hit


def fix_profile(d, o):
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
    effect = cosmetic(o.get("profileEffect"))
    if effect and up is not None:
        hit |= put(up, "profile_effect", {"id": effect["skuId"], "sku_id": effect["skuId"], "expires_at": None})
    if gp is not None and gp.get("banner"):
        keep = flag(o, "KeepServerBanner") and not flag(o, "DisableServerBanners")
        if flag(o, "DisableServerBanners") or (o.get("bannerUrl") and not keep):
            hit |= put(gp, "banner", None)
    if o.get("bannerUrl") and not (gp and gp.get("banner")):
        for p in (up, d.get("user") if isinstance(d.get("user"), dict) else None):
            if p is not None:
                hit |= put(p, "banner", image_hash(o["bannerUrl"]))
    return hit


def fix_author(m, o):
    tag = o.get("tag")
    if tag == "BOT":
        return put(m["author"], "bot", True)
    if tag == "NONE" and m["author"].get("bot"):
        return put(m["author"], "bot", False)
    return False


def rewrite(d, table):
    hit = False
    if "username" in d and d.get("id") in table:                     # a user
        hit |= fix_user(d, table[d["id"]])
    user = d.get("user")
    uid = user.get("id") if isinstance(user, dict) else d.get("user_id")
    if uid in table and "roles" in d:                                # a server member
        hit |= fix_member(d, table[uid])
    if uid in table and ("user_profile" in d or "guild_member_profile" in d):
        hit |= fix_profile(d, table[uid])
    author = d.get("author")
    if isinstance(author, dict) and author.get("id") in table:       # a message
        o = table[author["id"]]
        hit |= fix_author(d, o)
        member = d.get("member")
        if isinstance(member, dict) and not isinstance(member.get("user"), dict):
            hit |= fix_member(member, o)                             # a message's member has no user
    return hit


def apply(data):
    table = users()
    return bool(table) and walk(data, lambda d: rewrite(d, table))


def on_dispatch(event, data):
    return apply(data)


def on_response(req, data):
    if req.oncord_path == "/users/@me":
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
        r = urllib.request.Request(url, headers={"user-agent": "Mozilla/5.0"})
        with urllib.request.urlopen(r, timeout=10) as res:
            return res.read(MAX_IMAGE + 1)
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


def user_id(word):
    m = ID.match(word.strip())
    return (m.group(1) or m.group(2)) if m else None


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
    if field in ("avatarUrl", "bannerUrl") and not value.startswith(("http://", "https://", "file://", "/", "~")):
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
    uid = user_id(words[1]) if len(words) >= 2 else None
    if cmd == "list":
        if not table:
            return "Nobody edited yet: `editusers set <@id> <name>`"
        return "\n".join("<@{}> → {}".format(i, o.get("username") or ", ".join(k for k in o if o[k]))
                         for i, o in table.items())
    if cmd == "show" and uid:
        return describe(uid, table.get(uid, {}))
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
            return "<@{}> is now **{}** (for you).".format(uid, v)
        shown = ("on" if v else "off") if field in FLAGS else TAGS[v] if field == "tag" else (
            json.dumps(v) if isinstance(v, dict) else v)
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
        return ("Use `editusers set <@id> <name>`, `editusers set <@id> <field> <value>`, "
                "`editusers clear <@id> <field>`, `editusers show <@id>` or `editusers remove <@id>`. Fields: "
                + ", ".join(f"`{f}`" for f in FIELDS + tuple(FLAGS)))
    return None
