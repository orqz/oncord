# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows avatars, banners and icons big, from the menus of people, servers, group chats and messages: in a
dialog with buttons for your browser and the link, or in the browser where oncord can't draw one.
Picture hashes are noted from what Discord sends Phoenix; others are asked for (GET /users/{id}/profile,
GET /guilds/{id}). Animated pictures are always WebP, whatever the format setting."""

import re

import dialogs
from oncord_api import (
    CDN,
    Recent,
    api,
    copy_text,
    default_avatar,
    define_settings,
    fetch_message,
    fetch_profile,
    group_menu,
    guild_names,
    known_user,
    menu_update,
    message_menu,
    notify,
    open_link,
    server_menu,
    user_menu,
    walk,
)

NAME = "ViewIcons"
DESCRIPTION = "Shows avatars, banners and icons big"
CATEGORY = "Profiles"
HOW = "Right-click a person, server or message, then oncord"
NATIVE = True
PARTLY_NATIVE = True
RESTART_NEEDED = False
RUN_FIRST = True  # before EditUsers: at Discord, the address of a picture it made up leads nowhere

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

KEEP = 20000  # people
users = Recent(KEEP)  # user id -> {"avatar", "banner", "decoration", "name", "discriminator"}
member_avatars = Recent(KEEP)  # user id -> {guild id: {"avatar", "banner"}}, only for people who have one there
guilds = {}  # guild id -> {"icon", "banner", "name"}
groups = {}  # group chat's channel id -> {"icon", "name"}


def url(path, hash_):
    if hash_ is None:
        return None
    size = SETTINGS.store.imgSize
    if str(hash_).startswith("a_"):
        return f"{CDN}/{path}/{hash_}.webp?size={size}&animated=true"
    return f"{CDN}/{path}/{hash_}.{SETTINGS.store.format}?size={size}"


def note_user(u):
    uid = str(u["id"])
    rec = users.setdefault(uid, {})
    before = ("banner" in rec, rec.get("banner"), rec.get("decoration"))
    for k in ("avatar", "banner", "discriminator"):
        if k in u:
            rec[k] = u[k]
    deco = u.get("avatar_decoration_data")
    if isinstance(deco, dict) and deco.get("asset"):
        rec["decoration"] = deco["asset"]
    elif "avatar_decoration_data" in u:
        rec["decoration"] = None
    rec["name"] = u.get("global_name") or u.get("username") or rec.get("name")
    if ("banner" in rec, rec.get("banner"), rec.get("decoration")) != before:
        menu_update("user", uid)


def note_guild(g):
    if not g.get("id"):
        return
    props = g.get("properties") if isinstance(g.get("properties"), dict) else g
    rec = guilds.setdefault(str(g["id"]), {})
    before = [(k in rec, rec.get(k)) for k in ("icon", "banner")]
    for k in ("icon", "banner", "name"):
        if k in props:
            rec[k] = props[k]
    if [(k in rec, rec.get(k)) for k in ("icon", "banner")] != before:
        menu_update("server", str(g["id"]))


def note_group(c):
    if not isinstance(c, dict) or c.get("type") != 3 or not c.get("id"):
        return
    cid = str(c["id"])
    old = groups.get(cid, {})
    groups[cid] = {"icon": c.get("icon", old.get("icon")), "name": c.get("name", old.get("name"))}
    if groups[cid]["icon"] != old.get("icon"):
        menu_update("group", cid)


def note_pictures(gid, uid, avatar, banner):
    """Remember someone's pictures in one server, or that they have none there."""
    old = member_avatars.get(uid) or {}
    here = dict(old)  # a copy, as a menu may be reading the old one
    here.pop(gid, None)
    if avatar or banner:
        here[gid] = {"avatar": avatar, "banner": banner}
    if here:
        member_avatars[uid] = here
    else:
        member_avatars.pop(uid, None)
    if here != old:
        menu_update("user", uid)


def note_member(gid, m):
    u = m.get("user")
    if gid and isinstance(u, dict) and u.get("id") and ("avatar" in m or "banner" in m):
        note_pictures(str(gid), str(u["id"]), m.get("avatar"), m.get("banner"))


def scan(node, gid=None):
    def fn(d):
        if "username" in d and d.get("id"):
            note_user(d)
        if isinstance(d.get("user"), dict) and ("nick" in d or "joined_at" in d):
            note_member(d.get("guild_id") or gid, d)
        return False

    walk(node, fn)


def on_dispatch(event, data):
    if not isinstance(data, (dict, list)):
        return False
    if event == "READY" and isinstance(data, dict):
        for g in data.get("guilds") or []:
            if isinstance(g, dict):
                note_guild(g)
        for c in data.get("private_channels") or []:
            note_group(c)
    elif event in ("CHANNEL_CREATE", "CHANNEL_UPDATE"):
        note_group(data)
    elif event in ("GUILD_CREATE", "GUILD_UPDATE") and isinstance(data, dict):
        note_guild(data)
    gid = data.get("guild_id") if isinstance(data, dict) else None
    if event == "GUILD_CREATE" and isinstance(data, dict):
        gid = data.get("id")
    scan(data, gid)
    return False


def on_response(req, data):
    path = req.oncord_path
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
        note_pictures(str(gid), str(u["id"]), gm.get("avatar"), gp.get("banner"))
    users[str(u["id"])].setdefault("banner", None)  # a profile without one: they have no banner
    menu_update("user", str(u["id"]))
    return str(u["id"])


def user_icons(uid):
    """Links to every picture of theirs that oncord knows."""
    rec = know_user(uid)
    if not rec:
        return f"Don't know user {uid}."
    lines = [
        f"**{rec.get('name') or uid}**",
        "Avatar: " + (url(f"avatars/{uid}", rec.get("avatar")) or default_avatar(uid, rec.get("discriminator"))),
    ]
    names = guild_names(ask=False)
    for gid, m in member_avatars.get(uid, {}).items():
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
    if opened(avatar, f"Avatar of {rec.get('name') or uid}") is None:
        return None
    return user_icons(uid)


message_menu(NAME, "avatar", "View Author's Avatar", menu_avatar, icon="UserCircle")


def opened(link, what, height=100):
    """Show a picture in a dialog, else in your browser, or answer with its link. height: % of its width."""
    buttons = [("Open Original", f"open {link}"), ("Copy Link", f"copy {link}")]
    if dialogs.show(NAME, what, picture=link, height=height, buttons=buttons) or open_link(link):
        return None
    return f"{what}: {link}"


def on_command(args):
    """A click on a button of the dialog."""
    what, _, link = args.partition(" ")
    if what == "open":
        open_link(link)
    elif what == "copy":
        notify("Copied the picture's link." if copy_text(link) else link)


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


def menu_user_avatar(uid, _gid):
    rec = know_user(uid)
    if not rec:
        return f"Couldn't read user {uid}."
    link = url(f"avatars/{uid}", rec.get("avatar")) or default_avatar(uid, rec.get("discriminator"))
    return opened(link, f"Avatar of {rec.get('name') or uid}")


def menu_server_avatar(uid, gid):
    """Their avatar in this server, or in one where they have one."""
    name = (users.get(uid) or {}).get("name") or uid
    known = {g: m["avatar"] for g, m in member_avatars.get(uid, {}).items() if m["avatar"]}
    if not known:
        return f"{name} has no server avatar that oncord has seen."
    gid = gid if gid in known else next(iter(known))
    where = (guilds.get(gid) or {}).get("name") or "a server"
    return opened(url(f"guilds/{gid}/users/{uid}/avatars", known[gid]), f"Avatar of {name} in {where}")


def menu_decoration(uid, _gid):
    rec = users.get(uid) or {}
    if not rec.get("decoration"):
        return f"{rec.get('name') or uid} has no avatar decoration that oncord has seen."
    link = f"{CDN}/avatar-decoration-presets/{rec['decoration']}.png?size=1024&passthrough=true"
    return opened(link, f"Avatar decoration of {rec.get('name') or uid}")


def menu_user_banner(uid, gid):
    """Open their banner in that server, else their own."""
    rec = know_user(uid, banner=True)
    if not rec:
        return f"Couldn't read user {uid}."
    server = member_avatars.get(uid, {}).get(gid, {}).get("banner")
    if server:
        return opened(url(f"guilds/{gid}/users/{uid}/banners", server), "Server banner", 40)
    if not rec.get("banner"):
        return f"{rec.get('name') or uid} has no banner."
    return opened(url(f"banners/{uid}", rec["banner"]), f"Banner of {rec.get('name') or uid}", 40)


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
    return opened(url(f"banners/{gid}", rec["banner"]), f"Banner of {rec.get('name') or gid}", 56)


def menu_group_icon(cid):
    rec = groups.get(cid) or {}
    if not rec.get("icon"):
        return "This group has no icon that oncord has seen."
    return opened(url(f"channel-icons/{cid}", rec["icon"]), f"Icon of {rec.get('name') or 'this group'}")


def has_banner(uid):
    """None until oncord knows; the menu entry is shown then."""
    rec = users.get(uid) or {}
    if any(m["banner"] for m in member_avatars.get(uid, {}).values()):
        return True
    return bool(rec["banner"]) if "banner" in rec else None


def has_server_avatar(uid):
    return any(m["avatar"] for m in member_avatars.get(uid, {}).values())


def has_decoration(uid):
    return bool((users.get(uid) or {}).get("decoration"))


def group_has_icon(cid):
    return bool((groups.get(cid) or {}).get("icon"))


def server_has(what):
    """when() of a server's entry: None until oncord knows."""

    def when(gid):
        rec = guilds.get(gid) or {}
        return bool(rec[what]) if what in rec else None

    return when


user_menu(NAME, "avatar", "Show Avatar", menu_user_avatar)
user_menu(NAME, "server-avatar", "Show Server Avatar", menu_server_avatar, when=has_server_avatar)
user_menu(NAME, "decoration", "Show Avatar Decoration", menu_decoration, when=has_decoration)
user_menu(NAME, "banner", "Show Profile Banner", menu_user_banner, when=has_banner, shown_unknown=True)
server_menu(NAME, "icon", "Show Server Icon", menu_server_icon, when=server_has("icon"), shown_unknown=True)
server_menu(NAME, "banner", "Show Server Banner", menu_server_banner, when=server_has("banner"), shown_unknown=True)
group_menu(NAME, "group-icon", "Show Group Icon", menu_group_icon, when=group_has_icon)
