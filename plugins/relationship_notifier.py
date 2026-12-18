import re
import time

from oncord_api import notify, who

NAME = "RelationshipNotifier"
DESCRIPTION = "Tell you (in the oncord DM) when you're unfriended or removed from a server"
ENABLED_BY_DEFAULT = False

friends = {}    # user id -> name
guilds = {}     # guild id -> name
groups = {}     # group DM id -> name
mine = {}       # ids you removed yourself -> time
SELF = [re.compile(r"^/users/@me/relationships/(\d+)$"), re.compile(r"^/users/@me/guilds/(\d+)$"),
        re.compile(r"^/channels/(\d+)$"), re.compile(r"^/guilds/(\d+)/delete$"), re.compile(r"^/guilds/(\d+)$")]


def on_request(req):
    if req.method in ("DELETE", "POST"):
        for r in SELF:
            m = r.match(req.oncord_path)
            if m and (req.method == "DELETE" or r.pattern.endswith("delete$")):
                mine[m.group(1)] = time.time()


def by_me(i):
    return time.time() - mine.pop(i, 0) < 60


def on_dispatch(event, data):
    if event == "READY" and isinstance(data, dict):
        users = {u.get("id"): u for u in data.get("users") or [] if isinstance(u, dict)}
        friends.clear()
        for r in data.get("relationships") or []:
            if r.get("type") == 1:
                uid = r.get("user_id") or r.get("id")
                friends[uid] = who(r.get("user") or users.get(uid))
        guilds.clear()
        for g in data.get("guilds") or []:
            guilds[g.get("id")] = (g.get("properties") or {}).get("name") or g.get("name") or g.get("id")
        groups.clear()
        for c in data.get("private_channels") or []:
            if c.get("type") == 3:
                groups[c.get("id")] = c.get("name") or "a group chat"
    elif event == "RELATIONSHIP_ADD" and data.get("type") == 1:
        friends[data.get("id")] = who(data.get("user"))
    elif event == "RELATIONSHIP_REMOVE" and data.get("type") == 1:
        name = friends.pop(data.get("id"), None)
        if name and not by_me(data.get("id")):
            notify(f"💔 **{name}** removed you as a friend.")
    elif event == "GUILD_CREATE" and isinstance(data, dict):
        guilds[data.get("id")] = (data.get("properties") or {}).get("name") or data.get("name")
    elif event == "GUILD_DELETE" and isinstance(data, dict) and not data.get("unavailable"):
        name = guilds.pop(data.get("id"), None)
        if name and not by_me(data.get("id")):
            notify(f"🚪 You were removed from the server **{name}**.")
    elif event == "CHANNEL_CREATE" and data.get("type") == 3:
        groups[data.get("id")] = data.get("name") or "a group chat"
    elif event == "CHANNEL_DELETE" and data.get("type") == 3:
        name = groups.pop(data.get("id"), None)
        if name and not by_me(data.get("id")):
            notify(f"🚪 You were removed from the group **{name}**.")
    return False
