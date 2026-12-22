# SPDX-License-Identifier: GPL-3.0-or-later

import re
import threading
import time

import oncord_guilds
from oncord_api import config, define_settings, find_user, guild_names, my_id, notify, save_config, server_name

NAME = "RelationshipNotifier"
DESCRIPTION = "Tells you when you lose a friend, group or server"
CATEGORY = "Servers & Members"
ENABLED_BY_DEFAULT = False

SETTINGS = define_settings(
    NAME,
    {
        "notices": {
            "type": "bool",
            "label": "Notices",
            "description": "Also put a banner at the top of the window, so you can't miss it",
            "default": False,
            "hidden": True,
        },
        "offlineRemovals": {
            "type": "bool",
            "label": "While Discord was closed",
            "description": "Reports at the start what you lost in the meantime",
            "default": True,
        },
        "friends": {
            "type": "bool",
            "label": "Friends",
            "description": "Reports friends who removed you",
            "default": True,
        },
        "friendRequestCancels": {
            "type": "bool",
            "label": "Friend requests",
            "description": "Reports friend requests that were taken back",
            "default": True,
        },
        "servers": {
            "type": "bool",
            "label": "Servers",
            "description": "Reports servers you were removed from",
            "default": True,
        },
        "groups": {
            "type": "bool",
            "label": "Groups",
            "description": "Reports groups you were removed from",
            "default": True,
        },
    },
)

FRIEND, INCOMING = 1, 3
NAMED_MEMBERS = 4  # how many people an unnamed group is described with

names = {}  # user id -> unique username (every user we've seen)
rel = {}  # user id -> relationship type (all of them)
friends = {}  # user id -> unique username (type 1)
requests = {}  # user id -> unique username (type 3: incoming friend requests)
guilds = {}  # guild id -> name
unavailable = set()  # guild ids Discord says are in an outage
groups = {}  # group DM id -> name
me = [None]  # your user id (from READY)
mine = {}  # ids you removed yourself -> time
SELF = [
    re.compile(r"^/users/@me/relationships/(\d+)$"),
    re.compile(r"^/users/@me/guilds/(\d+)$"),
    re.compile(r"^/channels/(\d+)$"),
    re.compile(r"^/guilds/(\d+)/delete$"),
    re.compile(r"^/guilds/(\d+)$"),
]


def learn(user):
    """Note a user's username, with the #1234 some accounts still have."""
    if isinstance(user, dict) and user.get("id") and user.get("username"):
        number = user.get("discriminator") or "0"
        names[str(user["id"])] = user["username"] + (f"#{number}" if number != "0" else "")


def group_name(channel):
    """What a group is called; without a name of its own, who is in it."""
    if channel.get("name"):
        return channel["name"]
    people = [r for r in channel.get("recipients") or [] if isinstance(r, dict)]
    for user in people:
        learn(user)
    ids = [str(i) for i in channel.get("recipient_ids") or [r.get("id") for r in people]]
    shown = [names[i] for i in ids if i in names][:NAMED_MEMBERS]
    if not shown:
        return "without a name"
    more = len(ids) - len(shown)
    return ", ".join(shown) + (f" and {more} more" if more else "")


def guild_name(g):
    return server_name(g) or oncord_guilds.guild_name(g.get("id"))


def fill_names():
    names = guild_names()
    found = False
    for gid, name in list(guilds.items()):
        if name == gid and names.get(gid) and names[gid] != gid:
            guilds[gid] = names[gid]
            found = True
    if found:
        save()


def seed():
    """Switched on after READY: start from the servers the shared view has seen."""
    if me[0] is None and not guilds:
        for gid in oncord_guilds.guild_ids():
            guilds[gid] = oncord_guilds.guild_name(gid) or gid


def tell(text):
    notify(text)


def on_request(req):
    if req.method in ("DELETE", "POST"):
        for r in SELF:
            m = r.match(req.oncord_path)
            if m and (req.method == "DELETE" or r.pattern.endswith("delete$")):
                mine[m.group(1)] = time.time()


def by_me(i):
    return time.time() - mine.pop(i, 0) < 60


def _account():
    return me[0] or my_id()


def snapshot():
    return {"guilds": dict(guilds), "groups": dict(groups), "friends": dict(friends), "requests": dict(requests)}


def save():
    uid = _account()
    if not uid:
        return
    cfg = config(NAME)
    known = cfg.get("known") if isinstance(cfg.get("known"), dict) else {}
    snap = snapshot()
    if known.get(uid) == snap:
        return
    known[uid] = snap
    cfg["known"] = known
    try:
        save_config(NAME, cfg)
    except OSError:
        pass


def saved():
    uid = _account()
    known = config(NAME).get("known")
    old = known.get(uid) if uid and isinstance(known, dict) else None
    return old if isinstance(old, dict) else None


def set_relationship(uid, rtype, user=None):
    uid = str(uid)
    learn(user)
    rel[uid] = rtype
    friends.pop(uid, None)
    requests.pop(uid, None)
    name = names.get(uid) or uid
    if rtype == FRIEND:
        friends[uid] = name
    elif rtype == INCOMING:
        requests[uid] = name


def on_ready(data):
    user = data.get("user")
    me[0] = str(user["id"]) if isinstance(user, dict) and user.get("id") else None
    old = saved()
    users = {str(u.get("id")): u for u in data.get("users") or [] if isinstance(u, dict)}
    for u in users.values():
        learn(u)
    rel.clear()
    friends.clear()
    requests.clear()
    for r in data.get("relationships") or []:
        if isinstance(r, dict) and (r.get("user_id") or r.get("id")):
            uid = str(r.get("user_id") or r.get("id"))
            set_relationship(uid, r.get("type"), r.get("user") or users.get(uid))
    guilds.clear()
    unavailable.clear()
    for g in data.get("guilds") or []:
        if not isinstance(g, dict) or not g.get("id"):
            continue
        gid = str(g["id"])
        if g.get("unavailable"):
            unavailable.add(gid)
        guilds[gid] = guild_name(g) or ((old or {}).get("guilds") or {}).get(gid) or gid
    if any(name == gid for gid, name in guilds.items()):
        threading.Thread(target=fill_names, daemon=True, name="oncord-relationshipnotifier").start()
    groups.clear()
    for c in data.get("private_channels") or []:
        if isinstance(c, dict) and c.get("type") == 3 and c.get("id"):
            groups[str(c["id"])] = group_name(c)

    if old and SETTINGS.store.offlineRemovals:
        for text in lost_since(old):
            tell(text)
    save()


# saved list -> (its setting, what still has the entry now, the notice). A request counts as answered, not taken back,
# once there is any relationship with that person. Servers in an outage are in guilds too.
AWAY = {
    "friends": ("friends", friends, "{} stopped being your friend."),
    "requests": ("friendRequestCancels", rel, "{} took back their friend request."),
    "guilds": ("servers", guilds, "you left or lost the server {}."),
    "groups": ("groups", groups, "the group DM {} dropped you."),
}


def lost_since(old):
    """A notice for each entry of the saved lists that is gone now."""
    for kind, (setting, now, text) in AWAY.items():
        if not SETTINGS.get(setting):
            continue
        for i, name in (old.get(kind) or {}).items():
            if i not in now:
                yield "While you were away, " + text.format(names.get(i) or name)


def removed_relationship(uid, rtype):
    if by_me(uid):
        return
    if rtype == FRIEND and not SETTINGS.store.friends:
        return
    if rtype == INCOMING and not SETTINGS.store.friendRequestCancels:
        return
    if rtype not in (FRIEND, INCOMING):
        return

    def go(name):
        if not name:
            return
        if rtype == FRIEND:
            tell(f"{name} unfriended you.")
        else:
            tell(f"{name} took back their friend request.")

    name = names.get(uid)
    if name:
        go(name)
    else:
        def fetch():
            user, _status, _ = find_user(uid)
            if user:
                learn(user)
                go(names.get(uid))

        threading.Thread(target=fetch, daemon=True).start()


def on_dispatch(event, data):
    if event == "READY" and isinstance(data, dict):
        on_ready(data)
        return False
    if not isinstance(data, dict):
        return False
    seed()
    if event in ("RELATIONSHIP_ADD", "RELATIONSHIP_UPDATE"):
        uid = data.get("user_id") or data.get("id") or (data.get("user") or {}).get("id")
        if uid:
            set_relationship(uid, data.get("type", rel.get(str(uid))), data.get("user"))
            save()
    elif event == "RELATIONSHIP_REMOVE":
        uid = str(data.get("user_id") or data.get("id") or "")
        if uid:
            removed_relationship(uid, data.get("type", rel.get(uid)))
            rel.pop(uid, None)
            friends.pop(uid, None)
            requests.pop(uid, None)
            save()
    elif event == "GUILD_UPDATE" and data.get("id") and str(data["id"]) in guilds:
        guilds[str(data["id"])] = guild_name(data) or guilds[str(data["id"])]
        save()
    elif event == "GUILD_CREATE" and data.get("id"):
        gid = str(data["id"])
        unavailable.discard(gid)
        guilds[gid] = guild_name(data) or guilds.get(gid) or gid
        save()
    elif event == "GUILD_DELETE" and data.get("id"):
        gid = str(data["id"])
        if data.get("unavailable"):
            unavailable.add(gid)  # an outage, not a removal
            return False
        name = guilds.pop(gid, None)
        if name == gid:
            name = guild_names(ask=False).get(gid) or name
        mine_too = by_me(gid)
        save()
        if name and not mine_too and SETTINGS.store.servers:
            tell(f"You're out of the server {name} (kicked, banned or it was deleted).")
    elif event in ("CHANNEL_CREATE", "CHANNEL_UPDATE") and data.get("type") == 3 and data.get("id"):
        groups[str(data["id"])] = group_name(data)
        save()
    elif event == "CHANNEL_DELETE" and data.get("type") == 3 and data.get("id"):
        cid = str(data["id"])
        name = groups.pop(cid, None)
        mine_too = by_me(cid)
        save()
        if name is not None and not mine_too and SETTINGS.store.groups:
            tell(f"Someone took you out of the group DM {name}.")
    return False
