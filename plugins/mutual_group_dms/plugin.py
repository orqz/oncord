# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows the group DMs you share with someone. They come from READY and the channel events, so nothing is fetched."""

import oncord_guilds
import profile_lines
from oncord_api import CDN, user_menu

NAME = "MutualGroupDMs"
DESCRIPTION = "Lists the group chats you share with someone"
CATEGORY = "Profiles"
NATIVE = True
PARTLY_NATIVE = True
HOW = None

GROUP_DM = 3
FIRST = 5  # before "+3 more"
groups = {}  # channel id -> {"name": str or None, "icon": hash or None, "recipients": [user ids]}
users = {}
sections = profile_lines.Sections("groups")
nicknames = {}  # user id -> your friend nickname


def remember(user):
    if isinstance(user, dict) and user.get("id"):
        users[str(user["id"])] = user
        return str(user["id"])
    return None


def add_channel(c):
    if not isinstance(c, dict) or c.get("type") != GROUP_DM or not c.get("id"):
        return
    ids = [str(i) for i in c.get("recipient_ids") or []]
    for r in c.get("recipients") or []:
        rid = remember(r)
        if rid and rid not in ids:
            ids.append(rid)
    old = groups.get(c["id"], {})
    if not ids and "recipients" not in c and "recipient_ids" not in c:
        ids = old.get("recipients", [])  # an update without the member list
    groups[c["id"]] = {"name": c.get("name"), "icon": c.get("icon"), "recipients": ids}


EVENTS = (
    "READY",
    "CHANNEL_CREATE",
    "CHANNEL_UPDATE",
    "CHANNEL_DELETE",
    "CHANNEL_RECIPIENT_ADD",
    "CHANNEL_RECIPIENT_REMOVE",
    "RELATIONSHIP_ADD",
    "RELATIONSHIP_UPDATE",
)


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event == "READY":
        groups.clear()
        for u in data.get("users") or []:
            remember(u)
        for r in data.get("relationships") or []:
            if isinstance(r, dict) and r.get("id"):
                remember(r.get("user"))
                if r.get("nickname"):
                    nicknames[str(r["id"])] = r["nickname"]
        for c in data.get("private_channels") or []:
            add_channel(c)
    elif event in ("CHANNEL_CREATE", "CHANNEL_UPDATE"):
        add_channel(data)
    elif event == "CHANNEL_DELETE":
        groups.pop(data.get("id"), None)
    elif event in ("CHANNEL_RECIPIENT_ADD", "CHANNEL_RECIPIENT_REMOVE"):
        g = groups.get(data.get("channel_id"))
        uid = remember(data.get("user"))
        if g is not None and uid:
            if event == "CHANNEL_RECIPIENT_ADD" and uid not in g["recipients"]:
                g["recipients"].append(uid)
            elif event == "CHANNEL_RECIPIENT_REMOVE" and uid in g["recipients"]:
                g["recipients"].remove(uid)
    elif event in ("RELATIONSHIP_ADD", "RELATIONSHIP_UPDATE") and data.get("id"):
        remember(data.get("user"))
        if data.get("nickname"):
            nicknames[str(data["id"])] = data["nickname"]
        elif "nickname" in data:
            nicknames.pop(str(data["id"]), None)
    else:
        return False
    for uid, _gid in sections.people():  # a changed group, in the profiles opened so far
        show(uid)
    return False


def on_switch(on):
    """Start from the DMs the shared view has seen."""
    for c in oncord_guilds.private_channels() if on else ():
        for user in c["recipients"]:
            remember(user)
        add_channel(c)


def display(uid):
    u = users.get(uid) or {}
    return nicknames.get(uid) or u.get("global_name") or u.get("username") or uid


def some(names, limit):
    """The first few names, and how many more there are."""
    rest = len(names) - limit
    return ", ".join(names[:limit]) + (f" and {rest} more" if rest > 0 else "")


def group_name(g):
    if g["name"]:
        return g["name"]
    return some([display(u) for u in g["recipients"]], 3)


def shared(uid):
    return [g for g in groups.values() if uid in g["recipients"]]


def picture(cid, g, uid):
    """The group's own, or that of someone in it."""
    if g.get("icon"):
        return f"{CDN}/channel-icons/{cid}/{g['icon']}.png?size=80"
    for rid in [r for r in g["recipients"] if r != uid] + [uid]:
        avatar = (users.get(rid) or {}).get("avatar")
        if avatar:
            return f"{CDN}/avatars/{rid}/{avatar}.webp?size=80&quality=lossless"  # as the chat asks for it
    return ""


def show(uid):
    rows = []
    for cid, g in groups.items():
        if uid in g["recipients"]:
            count = len(g["recipients"]) + 1  # and you
            rows.append(profile_lines.item(group_name(g), picture(cid, g, uid), f"channel {cid}", f"{count} members"))
    sections.set(uid, None, profile_lines.ROWS, f"Mutual Groups ({len(rows)})", rows, first=FIRST)


def on_response(req, data):
    opened = profile_lines.opened(req, data)
    if opened:
        show(opened[0])
    return False


def menu_groups(uid, _gid):
    names = [group_name(g) for g in shared(uid)]
    if not names:
        return f"You share no group chats with {display(uid)}."
    return f"Group chats with {display(uid)} ({len(names)}): {some([n[:40] for n in names], 5)}"


user_menu(NAME, "groups", "Show Mutual Groups", menu_groups)
