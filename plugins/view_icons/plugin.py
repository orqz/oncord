# SPDX-License-Identifier: GPL-3.0-or-later

import re

from oncord_api import (
    CDN,
    api,
    default_avatar,
    define_settings,
    fetch_message,
    fetch_profile,
    guild_names,
    ids_by_name,
    known_user,
    menu_update,
    message_menu,
    open_link,
    server_menu,
    user_menu,
    walk,
)

NAME = "ViewIcons"
DESCRIPTION = "Opens avatars, banners and icons at full size"
CATEGORY = "Profiles"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "format": {
            "type": "select",
            "label": "Format",
            "description": "The file type of still pictures",
            "default": "webp",
            "options": [("webp", "webp"), ("png", "png"), ("jpg", "jpg")],
        },
        "imgSize": {
            "type": "select",
            "label": "Size",
            "description": "How many pixels wide the picture is",
            "default": "1024",
            "options": [(n, n) for n in ("128", "256", "512", "1024", "2048", "4096")],
        },
    },
)

ID = re.compile(r"(\d+)")
users = {}  # user id -> {"avatar", "banner", "decoration", "name", "discriminator"}
member_avatars = {}
guilds = {}  # guild id -> {"icon", "banner", "name"}
groups = {}
KEEP = 20000


def url(path, hash_):
    if hash_ is None:
        return None
    size = SETTINGS.store.imgSize
    if str(hash_).startswith("a_"):
        return f"{CDN}/{path}/{hash_}.webp?size={size}&animated=true"
    return f"{CDN}/{path}/{hash_}.{SETTINGS.store.format}?size={size}"


def note_user(u):
    uid = str(u["id"])
    if len(users) > KEEP and uid not in users:
        return
    rec = users.setdefault(uid, {})
    before = ("banner" in rec, rec.get("banner"))
    for k in ("avatar", "banner", "discriminator"):
        if k in u:
            rec[k] = u[k]
    deco = u.get("avatar_decoration_data")
    if isinstance(deco, dict) and deco.get("asset"):
        rec["decoration"] = deco["asset"]
    elif "avatar_decoration_data" in u:
        rec["decoration"] = None
    rec["name"] = u.get("global_name") or u.get("username") or rec.get("name")
    if ("banner" in rec, rec.get("banner")) != before:
        menu_update("user", uid)


def note_guild(g):
    if not g.get("id"):
        return
    props = g.get("properties") if isinstance(g.get("properties"), dict) else g
    rec = guilds.setdefault(str(g["id"]), {})
    before = ("banner" in rec, rec.get("banner"))
    for k in ("icon", "banner", "name"):
        if k in props:
            rec[k] = props[k]
    if ("banner" in rec, rec.get("banner")) != before:
        menu_update("server", str(g["id"]))


def note_member(gid, m):
    u = m.get("user")
    if gid and isinstance(u, dict) and u.get("id") and ("avatar" in m or "banner" in m):
        member_avatars[(str(gid), str(u["id"]))] = {"avatar": m.get("avatar"), "banner": m.get("banner")}


def scan(node, gid=None):
    def fn(d):
        if "username" in d and d.get("id"):
            note_user(d)
        if isinstance(d.get("user"), dict) and ("nick" in d or "joined_at" in d):
            note_member(d.get("guild_id") or gid, d)
        if d.get("type") == 3 and "recipients" in d and d.get("id"):
            groups[str(d["id"])] = {"icon": d.get("icon"), "name": d.get("name")}
        return False

    walk(node, fn)


def on_dispatch(event, data):
    if not isinstance(data, (dict, list)):
        return False
    if event == "READY" and isinstance(data, dict):
        for g in data.get("guilds") or []:
            if isinstance(g, dict):
                note_guild(g)
    elif event in ("GUILD_CREATE", "GUILD_UPDATE") and isinstance(data, dict):
        note_guild(data)
    gid = data.get("guild_id") if isinstance(data, dict) else None
    if event == "GUILD_CREATE" and isinstance(data, dict):
        gid = data.get("id")
    scan(data, gid)
    return False


def on_response(req, data):
    path = getattr(req, "oncord_path", "")
    if path == "/users/@me/guilds" and isinstance(data, list):
        for g in data:
            if isinstance(g, dict):
                note_guild(g)
    m = re.match(r"^/guilds/(\d+)$", path)
    if m and isinstance(data, dict):
        note_guild(data)
    m = re.match(r"^/users/(\d+|@me)/profile$", path)
    if m and isinstance(data, dict):
        profile(data)
    scan(data)
    return False


def profile(data):
    u = data.get("user")
    if not isinstance(u, dict) or not u.get("id"):
        return None
    note_user(u)
    up = data.get("user_profile") or {}
    if "banner" in up and up.get("banner"):
        users[str(u["id"])]["banner"] = up["banner"]
    gm = data.get("guild_member") or {}
    gp = data.get("guild_member_profile") or {}
    gid = gp.get("guild_id")
    if gid and (gm.get("avatar") or gp.get("banner")):
        member_avatars[(str(gid), str(u["id"]))] = {"avatar": gm.get("avatar"), "banner": gp.get("banner")}
    users[str(u["id"])].setdefault("banner", None)  # a profile without one: they have no banner
    menu_update("user", str(u["id"]))
    return str(u["id"])


def user_icons(uid):
    if uid not in users or "avatar" not in users[uid]:
        status, data = fetch_profile(uid)
        if status == 200 and isinstance(data, dict):
            profile(data)
        elif known_user(uid):
            note_user(known_user(uid))
    rec = users.get(uid)
    if not rec:
        return f"Don't know user {uid}."
    lines = [
        f"**{rec.get('name') or uid}**",
        "Avatar: " + (url(f"avatars/{uid}", rec.get("avatar")) or default_avatar(uid, rec.get("discriminator"))),
    ]
    names = guild_names(ask=False)
    for (gid, u), m in member_avatars.items():
        if u != uid:
            continue
        where = names.get(gid) or guilds.get(gid, {}).get("name") or gid
        if m.get("avatar"):
            lines.append(f"Server avatar ({where}): " + url(f"guilds/{gid}/users/{uid}/avatars", m["avatar"]))
        if m.get("banner"):
            lines.append(f"Server banner ({where}): " + url(f"guilds/{gid}/users/{uid}/banners", m["banner"]))
    if rec.get("banner"):
        lines.append("Banner: " + url(f"banners/{uid}", rec["banner"]))
    if rec.get("decoration"):
        lines.append(
            f"Avatar decoration: {CDN}/avatar-decoration-presets/{rec['decoration']}.png?size=4096&passthrough=true"
        )
    return "\n".join(lines)


def find_guild(text):
    if text.isdigit():
        return text
    names = {**{g: r.get("name") for g, r in guilds.items()}, **guild_names()}
    hits = ids_by_name(names, text)
    return hits[0] if len(hits) == 1 else None


def server_icons(text):
    gid = find_guild(text)
    if not gid:
        return "No (single) server called that."
    rec = guilds.get(gid)
    if not rec or "icon" not in rec:
        status, data = api("GET", f"/guilds/{gid}")
        if status == 200 and isinstance(data, dict):
            note_guild(data)
        rec = guilds.get(gid)
    if not rec:
        return f"Couldn't read server {gid}."
    lines = [f"**{rec.get('name') or gid}**"]
    lines.append("Icon: " + (url(f"icons/{gid}", rec.get("icon")) or "none"))
    if rec.get("banner"):
        lines.append("Banner: " + url(f"banners/{gid}", rec["banner"]))
    return "\n".join(lines)


def group_icon(cid):
    rec = groups.get(cid)
    if rec is None:
        status, data = api("GET", f"/channels/{cid}")
        if status == 200 and isinstance(data, dict):
            rec = groups[cid] = {"icon": data.get("icon"), "name": data.get("name")}
    if not rec:
        return f"Don't know group {cid}."
    return f"**{rec.get('name') or cid}**\nIcon: " + (url(f"channel-icons/{cid}", rec.get("icon")) or "none")


def on_command(args):
    a = (args or "").split(None, 1)
    if len(a) == 2:
        kind, rest = a[0].lower(), a[1].strip()
        m = ID.search(rest)
        if kind == "user" and m:
            return user_icons(m.group(1))
        if kind in ("server", "guild"):
            return server_icons(rest)
        if kind == "group" and m:
            return group_icon(m.group(1))
    return "Use: icons user <id> · icons server <id or name> · icons group <channel id>"


def menu_avatar(cid, mid):
    """Open the author's avatar, or answer with their links if no browser opens."""
    msg, _problem = fetch_message(cid, mid)
    author = (msg or {}).get("author")
    if not isinstance(author, dict) or not author.get("id"):
        return "Couldn't read that message."
    note_user(author)
    uid = str(author["id"])
    rec = users.get(uid, {})
    avatar = url(f"avatars/{uid}", rec.get("avatar")) or default_avatar(uid, rec.get("discriminator"))
    if open_link(avatar):
        return None
    return user_icons(uid)


message_menu(NAME, "avatar", "View Author's Avatar", menu_avatar, icon="UserCircle")


def opened(link, what):
    """Open a picture in your browser, or answer with its link."""
    if open_link(link):
        return None
    return f"{what}: {link}"


def know_user(uid, banner=False):
    """The person's record, asking Discord when it's missing what we need."""
    rec = users.get(uid) or {}
    if "avatar" not in rec or (banner and "banner_checked" not in rec):
        status, data = fetch_profile(uid)
        if status == 200 and isinstance(data, dict):
            profile(data)
        elif "avatar" not in rec and known_user(uid):
            note_user(known_user(uid))
        users.setdefault(uid, {})["banner_checked"] = True
    return users.get(uid)


def menu_user_avatar(uid, gid):
    """Open their avatar; the answer has the link of their server avatar, if any."""
    rec = know_user(uid)
    if not rec:
        return f"Couldn't read user {uid}."
    link = url(f"avatars/{uid}", rec.get("avatar")) or default_avatar(uid, rec.get("discriminator"))
    answer = opened(link, f"Avatar of {rec.get('name') or uid}")
    server = member_avatars.get((gid, uid), {}).get("avatar") if gid else None
    if server:
        extra = "Server avatar here: " + url(f"guilds/{gid}/users/{uid}/avatars", server)
        return f"{answer}\n{extra}" if answer else extra
    return answer


def menu_user_banner(uid, gid):
    """Open their banner in that server, else their own."""
    rec = know_user(uid, banner=True)
    if not rec:
        return f"Couldn't read user {uid}."
    server = member_avatars.get((gid, uid), {}).get("banner") if gid else None
    if server:
        return opened(url(f"guilds/{gid}/users/{uid}/banners", server), "Server banner")
    if not rec.get("banner"):
        return f"{rec.get('name') or uid} has no banner."
    return opened(url(f"banners/{uid}", rec["banner"]), f"Banner of {rec.get('name') or uid}")


def know_guild(gid):
    rec = guilds.get(gid)
    if not rec or "icon" not in rec:
        status, data = api("GET", f"/guilds/{gid}")
        if status == 200 and isinstance(data, dict):
            note_guild(data)
    return guilds.get(gid)


def menu_server_icon(gid):
    rec = know_guild(gid)
    if not rec:
        return f"Couldn't read server {gid}."
    if not rec.get("icon"):
        return f"{rec.get('name') or gid} has no icon."
    return opened(url(f"icons/{gid}", rec["icon"]), f"Icon of {rec.get('name') or gid}")


def menu_server_banner(gid):
    rec = know_guild(gid)
    if not rec:
        return f"Couldn't read server {gid}."
    if not rec.get("banner"):
        return f"{rec.get('name') or gid} has no banner."
    return opened(url(f"banners/{gid}", rec["banner"]), f"Banner of {rec.get('name') or gid}")


def has_banner(uid):
    """None until oncord knows; the menu entry is shown then."""
    rec = users.get(uid) or {}
    if any(b.get("banner") for (_g, u), b in list(member_avatars.items()) if u == uid):
        return True
    return bool(rec["banner"]) if "banner" in rec else None


def server_has_banner(gid):
    rec = guilds.get(gid) or {}
    return bool(rec["banner"]) if "banner" in rec else None


user_menu(NAME, "avatar", "Open Avatar", menu_user_avatar)
user_menu(NAME, "banner", "Open Profile Banner", menu_user_banner, when=has_banner, shown_unknown=True)
server_menu(NAME, "icon", "Open Server Icon", menu_server_icon)
server_menu(NAME, "banner", "Open Server Banner", menu_server_banner, when=server_has_banner, shown_unknown=True)
