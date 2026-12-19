import re

from oncord_api import define_settings

NAME = "ShowMeYourName"
DESCRIPTION = "Display usernames next to nicks, or no nicks at all"
ENABLED_BY_DEFAULT = False

SETTINGS = define_settings(NAME, {
    "mode": {"type": "select", "label": "Mode", "description": "How to display usernames and nicks",
             "default": "user-nick",
             "options": [("user-nick", "Username then nickname"), ("nick-user", "Nickname then username"),
                         ("user", "Username only"), ("nick", "Nickname only")]},
    "friendNicknames": {"type": "select", "label": "Friend nicknames",
                        "description": "How to prioritise friend nicknames over server nicknames",
                        "default": "dms",
                        "options": [("dms", "Show friend nicknames only in direct messages"),
                                    ("always", "Prefer friend nicknames over server nicknames"),
                                    ("fallback", "Prefer server nicknames over friend nicknames")]},
    "displayNames": {"type": "bool", "label": "Display names",
                     "description": "Use display names in place of usernames", "default": False},
    "inReplies": {"type": "bool", "label": "In replies",
                  "description": "Also apply functionality to reply previews", "default": False},
})

MESSAGE_PATHS = re.compile(r"/messages|/pins")
friend_nicks = {}
dm_channels = set()


def note_relationship(r):
    if not isinstance(r, dict):
        return
    uid = r.get("id") or r.get("user_id") or (r.get("user") or {}).get("id")
    if not uid:
        return
    if r.get("nickname"):
        friend_nicks[uid] = r["nickname"]
    else:
        friend_nicks.pop(uid, None)


def note_channel(c):
    if isinstance(c, dict) and c.get("id") and c.get("type") in (1, 3):
        dm_channels.add(c["id"])


def name_for(m, is_reply):
    author = m["author"]
    member = m.get("member") if isinstance(m.get("member"), dict) else None
    store = SETTINGS.store
    username = author.get("username") or ""
    if store.displayNames:
        username = author.get("global_name") or username
    server_nick = member.get("nick") if member else None
    nick = server_nick or author.get("global_name") or username
    friend = friend_nicks.get(author.get("id"))
    if friend:
        private = not m.get("guild_id") and member is None and m.get("channel_id") in dm_channels
        mode = store.friendNicknames
        if mode == "always" or (mode == "dms" and private) or (mode == "fallback" and not server_nick):
            nick = friend
    if (is_reply and not store.inReplies) or (username.lower() == nick.lower() and store.mode != "user"):
        return nick
    if store.mode == "user-nick":
        return f"{username} ({nick})"
    if store.mode == "nick-user":
        return f"{nick} ({username})"
    if store.mode == "nick":
        return nick
    return username


def rename(m, is_reply=False):
    if not isinstance(m, dict) or not isinstance(m.get("author"), dict) or not m["author"].get("username"):
        return False
    name = name_for(m, is_reply)
    member = m.get("member")
    if isinstance(member, dict):
        if (member.get("nick") or m["author"].get("global_name") or m["author"]["username"]) == name:
            return False
        member["nick"] = name
        return True
    if (m["author"].get("global_name") or m["author"]["username"]) == name:
        return False
    m["author"]["global_name"] = name
    return True


def fix_message(m):
    changed = rename(m)
    ref = m.get("referenced_message")
    if isinstance(ref, dict) and SETTINGS.store.inReplies:
        changed |= rename(ref, is_reply=True)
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
            dm_channels.add(data["channel_id"])
        return fix_message(data)
    return False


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
