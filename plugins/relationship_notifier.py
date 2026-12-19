import re
import threading
import time

from oncord_api import api, config, define_settings, my_id, notify, save_config

NAME = "RelationshipNotifier"
DESCRIPTION = "Notifies you when a friend, group chat, or server removes you."
ENABLED_BY_DEFAULT = False

SETTINGS = define_settings(NAME, {
    "notices": {"type": "bool", "label": "Notices",
                "description": "Also show a notice at the top of your screen when removed "
                               "(use this if you don't want to miss any notifications).",
                "default": False},
    "offlineRemovals": {"type": "bool", "label": "Offline removals",
                        "description": "Notify you when starting discord if you were removed while offline.",
                        "default": True},
    "friends": {"type": "bool", "label": "Friends", "description": "Notify when a friend removes you",
                "default": True},
    "friendRequestCancels": {"type": "bool", "label": "Friend request cancels",
                             "description": "Notify when a friend request is cancelled", "default": True},
    "servers": {"type": "bool", "label": "Servers", "description": "Notify when removed from a server",
                "default": True},
    "groups": {"type": "bool", "label": "Groups", "description": "Notify when removed from a group chat",
               "default": True},
})

FRIEND, BLOCKED, INCOMING, OUTGOING = 1, 2, 3, 4

names = {}      # user id -> unique username (every user we've seen)
rel = {}
friends = {}    # user id -> unique username (type 1)
requests = {}   # user id -> unique username (type 3: incoming friend requests)
guilds = {}     # guild id -> name
unavailable = set()   # guild ids Discord says are in an outage
groups = {}     # group DM id -> name
me = [None]     # your user id (from READY)
mine = {}       # ids you removed yourself -> time
SELF = [re.compile(r"^/users/@me/relationships/(\d+)$"), re.compile(r"^/users/@me/guilds/(\d+)$"),
        re.compile(r"^/channels/(\d+)$"), re.compile(r"^/guilds/(\d+)/delete$"), re.compile(r"^/guilds/(\d+)$")]


def unique_username(user):
    if not isinstance(user, dict) or not user.get("username"):
        return None
    d = user.get("discriminator")
    return user["username"] if d in (None, "", "0") else f"{user['username']}#{d}"


def learn(user):
    if isinstance(user, dict) and user.get("id") and user.get("username"):
        names[str(user["id"])] = unique_username(user)


def group_name(c, users=None):
    if c.get("name"):
        return c["name"]
    recipients = c.get("recipients")
    if not isinstance(recipients, list) or not recipients:
        recipients = [(users or {}).get(str(i)) or {} for i in c.get("recipient_ids") or []]
    return ", ".join(r.get("username") or "" for r in recipients if isinstance(r, dict))


def guild_name(g):
    return (g.get("properties") or {}).get("name") or g.get("name")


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
    groups.clear()
    for c in data.get("private_channels") or []:
        if isinstance(c, dict) and c.get("type") == 3 and c.get("id"):
            groups[str(c["id"])] = group_name(c, users)

    if old and SETTINGS.store.offlineRemovals:
        if SETTINGS.store.groups:
            for gid, name in (old.get("groups") or {}).items():
                if gid not in groups:
                    tell(f"You are no longer in the group {name}.")
        if SETTINGS.store.servers:
            for gid, name in (old.get("guilds") or {}).items():
                if gid not in guilds and gid not in unavailable:
                    tell(f"You are no longer in the server {name}.")
        if SETTINGS.store.friends:
            for uid, name in (old.get("friends") or {}).items():
                if uid not in friends:
                    tell(f"You are no longer friends with {names.get(uid) or name}.")
        if SETTINGS.store.friendRequestCancels:
            for uid, name in (old.get("requests") or {}).items():
                if uid in requests or rel.get(uid) in (FRIEND, BLOCKED, OUTGOING):
                    continue
                tell(f"Friend request from {names.get(uid) or name} has been revoked.")
    save()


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
            tell(f"{name} removed you as a friend.")
        else:
            tell(f"A friend request from {name} has been removed.")

    name = names.get(uid)
    if name:
        go(name)
    else:
        def fetch():
            status, user = api("GET", f"/users/{uid}")
            if status == 200:
                learn(user)
                go(names.get(uid))
        threading.Thread(target=fetch, daemon=True).start()


def on_dispatch(event, data):
    if event == "READY" and isinstance(data, dict):
        on_ready(data)
        return False
    if not isinstance(data, dict):
        return False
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
    elif event == "GUILD_CREATE" and data.get("id"):
        gid = str(data["id"])
        unavailable.discard(gid)
        guilds[gid] = guild_name(data) or guilds.get(gid) or gid
        save()
    elif event == "GUILD_DELETE" and data.get("id"):
        gid = str(data["id"])
        if data.get("unavailable"):
            unavailable.add(gid)   # an outage, not a removal
            return False
        name = guilds.pop(gid, None)
        mine_too = by_me(gid)
        save()
        if name and not mine_too and SETTINGS.store.servers:
            tell(f"You were removed from the server {name}.")
    elif event in ("CHANNEL_CREATE", "CHANNEL_UPDATE") and data.get("type") == 3 and data.get("id"):
        groups[str(data["id"])] = group_name(data)
        save()
    elif event == "CHANNEL_DELETE" and data.get("type") == 3 and data.get("id"):
        cid = str(data["id"])
        name = groups.pop(cid, None)
        mine_too = by_me(cid)
        save()
        if name is not None and not mine_too and SETTINGS.store.groups:
            tell(f"You were removed from the group {name}.")
    return False
