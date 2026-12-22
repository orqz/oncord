# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import my_id, user_id_in, user_menu

NAME = "MutualGroupDMs"
DESCRIPTION = "Lists the group chats you share with someone"
CATEGORY = "Profiles"
ENABLED_BY_DEFAULT = False

GROUP_DM = 3
groups = {}  # channel id -> {"name": str or None, "recipients": [user ids]}
users = {}  # user id -> user object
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
    groups[c["id"]] = {"name": c.get("name"), "recipients": ids}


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
    return False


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
    return [(cid, g) for cid, g in groups.items() if uid in g["recipients"]]


def on_command(args):
    if not args.strip():
        return None
    uid = user_id_in(args.strip())
    if not uid:
        return "Use: mutualgroupdms <user id or @mention>"
    if uid == my_id():
        return "That's you."
    lines = [
        f"- {group_name(g)}, {len(g['recipients']) + 1} people: https://discord.com/channels/@me/{cid}"
        for cid, g in shared(uid)
    ]
    if not lines:
        return f"You share no group chats with <@{uid}>."
    return "\n".join([f"Group chats with <@{uid}> ({len(lines)}):", *lines])


SHOW = 5


def menu_groups(uid, gid):
    names = [group_name(g) for _cid, g in shared(uid)]
    if not names:
        return f"You share no group chats with {display(uid)}."
    return f"Group chats with {display(uid)} ({len(names)}): {some([n[:40] for n in names], SHOW)}"


user_menu(NAME, "groups", "Show Mutual Groups", menu_groups)
