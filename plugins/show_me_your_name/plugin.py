# SPDX-License-Identifier: GPL-3.0-or-later

import re

from oncord_api import MEMBER_PATH, Recent, define_settings, drop_ours, fits, someone_else

NAME = "ShowMeYourName"
DESCRIPTION = "Shows other people's usernames next to nicknames or in place of them"
CATEGORY = "Appearance"
ENABLED_BY_DEFAULT = False

SETTINGS = define_settings(
    NAME,
    {
        "mode": {
            "type": "select",
            "label": "Names",
            "description": "Which names show and in which order",
            "default": "user-nick",
            "options": [
                ("user-nick", "user name (nickname)"),
                ("nick-user", "nickname (user name)"),
                ("user", "Username only"),
                ("nick", "Nickname only"),
            ],
        },
        "friendNicknames": {
            "type": "select",
            "label": "Friend nicknames",
            "description": "When the nickname you gave a friend is used",
            "default": "dms",
            "options": [
                ("dms", "Friend nicknames in DMs only"),
                ("always", "Friend nickname wins"),
                ("fallback", "Server nickname wins"),
            ],
        },
        "displayNames": {
            "type": "bool",
            "label": "Use display names",
            "description": "Shows the display name where the username would be",
            "default": False,
        },
        "inReplies": {
            "type": "bool",
            "label": "In replies",
            "description": "Changes the names in reply previews too",
            "default": False,
        },
    },
)

MESSAGE_PATHS = re.compile(r"/messages|/pins")
friend_nicks = {}  # user id -> your nickname for that friend
written = Recent(5000)  # user id -> the names we wrote for them
dm_channels = set()  # DM and group DM channel ids


def note_relationship(r):
    if not isinstance(r, dict):
        return
    uid = r.get("id") or r.get("user_id") or (r.get("user") or {}).get("id")
    if not uid:
        return
    if r.get("nickname") and fits(r, "nickname"):
        friend_nicks[uid] = r["nickname"]
    else:
        friend_nicks.pop(uid, None)


def note_channel(c):
    if isinstance(c, dict) and c.get("id") and c.get("type") in (1, 3):
        dm_channels.add(c["id"])


def nickname_of(m):
    """What you'd call the author here: the first name there is, best one first."""
    author, member = m["author"], m.get("member")
    in_server = isinstance(member, dict)
    server = member.get("nick") if in_server else None
    friend = friend_nicks.get(author.get("id"))
    in_dm = not in_server and not m.get("guild_id") and m.get("channel_id") in dm_channels
    best = {
        "always": (friend, server),
        "fallback": (server, friend),
        "dms": (friend if in_dm else None, server),
    }[SETTINGS.store.friendNicknames]
    return next(filter(None, (*best, author.get("global_name"), author["username"])))


def name_for(m):
    """The name to show for the author. The mode's id says which names, in order."""
    author = m["author"]
    account = SETTINGS.store.displayNames and author.get("global_name") or author["username"]
    names = {"user": account, "nick": nickname_of(m)}
    first, *second = (names[part] for part in SETTINGS.store.mode.split("-"))
    if not second:
        return first
    if first.casefold() == second[0].casefold():
        return names["nick"]
    return f"{first} ({second[0]})"


def rename(m):
    if not isinstance(m, dict) or not isinstance(m.get("author"), dict) or not m["author"].get("username"):
        return False
    if not someone_else(m["author"].get("id")):
        return False
    uid = str(m["author"]["id"])
    member = m.get("member")
    now = member.get("nick") if isinstance(member, dict) else m["author"].get("global_name")
    if now and now in written.get(uid, ()):
        return False  # already ours: a copy sent again
    name = name_for(m)
    if isinstance(member, dict):  # a server message shows the member's nick
        if (member.get("nick") or m["author"].get("global_name") or m["author"]["username"]) == name:
            return False
        member["nick"] = name
        written[uid] = written.get(uid, frozenset()) | {name}
        return True
    if (m["author"].get("global_name") or m["author"]["username"]) == name:
        return False
    m["author"]["global_name"] = name
    written[uid] = written.get(uid, frozenset()) | {name}
    return True


def fix_message(m):
    changed = rename(m)
    ref = m.get("referenced_message")
    if isinstance(ref, dict) and SETTINGS.store.inReplies:
        changed |= rename(ref)
    return changed


def messages_in(node):
    found = []
    stack = [node]
    while stack:
        n = stack.pop()
        if isinstance(n, dict):
            if isinstance(n.get("author"), dict) and "channel_id" in n and "id" in n:
                found.append(n)
                continue
            stack.extend(v for v in n.values() if isinstance(v, (dict, list)))
        elif isinstance(n, list):
            stack.extend(v for v in n if isinstance(v, (dict, list)))
    return found


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event == "READY":
        for r in data.get("relationships") or ():
            note_relationship(r)
        for c in data.get("private_channels") or ():
            note_channel(c)
        return False
    if event in ("RELATIONSHIP_ADD", "RELATIONSHIP_UPDATE"):
        note_relationship(data)
        return False
    if event == "RELATIONSHIP_REMOVE":
        friend_nicks.pop(data.get("id"), None)
        return False
    if event == "CHANNEL_CREATE":
        note_channel(data)
        return False
    if event in ("MESSAGE_CREATE", "MESSAGE_UPDATE"):
        if not data.get("guild_id") and data.get("channel_id"):
            dm_channels.add(data["channel_id"])  # no guild_id on a gateway message: a DM
        return fix_message(data)
    return False


def on_resend(event, data):
    """A copy of a message that another plugin sends again."""
    return fix_message(data)


def on_request(req):
    """You save someone's nickname: the box may have been filled with our name."""
    m = MEMBER_PATH.match(req.oncord_path)
    if m and req.method == "PATCH":
        drop_ours(req, {"nick": written.get(m.group(1), ())})


def on_response(req, data):
    path = req.oncord_path
    if path == "/users/@me/relationships" and isinstance(data, list):
        for r in data:
            note_relationship(r)
        return False
    if path in ("/users/@me/channels", "/users/@me/private-channels") and isinstance(data, list):
        for c in data:
            note_channel(c)
        return False
    if not MESSAGE_PATHS.search(path):
        return False
    changed = False
    for m in messages_in(data):
        changed |= fix_message(m)
    return changed
