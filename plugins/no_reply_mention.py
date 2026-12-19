from collections import OrderedDict

from oncord_api import define_settings, id_list, outgoing_message, set_json_body

NAME = "NoReplyMention"
DESCRIPTION = "Disables reply pings by default"
ENABLED_BY_DEFAULT = False
KEEP = 20000

SETTINGS = define_settings(NAME, {
    "userList": {"type": "string", "label": "User list",
                 "description": "List of user ids to allow or exempt pings for (separated by commas or spaces)",
                 "default": "1234567890123445,1234567890123445"},
    "roleList": {"type": "string", "label": "Role list",
                 "description": "List of role ids to allow or exempt pings for (separated by commas or spaces)",
                 "default": "1234567890123445,1234567890123445"},
    "shouldPingListed": {"type": "select", "label": "Behaviour", "description": "Behaviour", "default": True,
                         "options": [(False, "Do not ping the listed users / roles"),
                                     (True, "Only ping the listed users / roles")]},
    "inverseShiftReply": {"type": "bool", "label": "Inverse shift reply",
                          "description": "Invert Discord's shift replying behaviour (enable to make shift reply mention user)",
                          "default": False},
})

authors = OrderedDict()   # message id -> (author id, guild id or None)
roles = {}                # (guild id, user id) -> [role ids]
channel_guild = {}        # channel id -> guild id


def note_message(m, guild_id=None):
    if not isinstance(m, dict) or not m.get("id") or not isinstance(m.get("author"), dict):
        return
    g = m.get("guild_id") or guild_id or channel_guild.get(m.get("channel_id"))
    authors[m["id"]] = (m["author"].get("id"), g)
    authors.move_to_end(m["id"])
    while len(authors) > KEEP:
        authors.popitem(last=False)
    member = m.get("member")
    if g and isinstance(member, dict) and isinstance(member.get("roles"), list):
        roles[(g, m["author"]["id"])] = member["roles"]


def note_member(g, member):
    if g and isinstance(member, dict) and isinstance(member.get("roles"), list):
        uid = (member.get("user") or {}).get("id") or member.get("user_id")
        if uid:
            roles[(g, uid)] = member["roles"]


def note_guild(guild):
    if not isinstance(guild, dict) or not guild.get("id"):
        return
    g = guild["id"]
    for c in (guild.get("channels") or []) + (guild.get("threads") or []):
        if isinstance(c, dict) and c.get("id"):
            channel_guild[c["id"]] = g
    for mem in guild.get("members") or []:
        note_member(g, mem)


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event in ("MESSAGE_CREATE", "MESSAGE_UPDATE"):
        note_message(data)
        if data.get("guild_id") and data.get("channel_id"):
            channel_guild[data["channel_id"]] = data["guild_id"]
    elif event == "READY":
        guilds = data.get("guilds") or []
        for guild in guilds:
            note_guild(guild)
        for i, mems in enumerate(data.get("merged_members") or []):
            if i < len(guilds) and isinstance(guilds[i], dict):
                for mem in mems or []:
                    note_member(guilds[i].get("id"), mem)
    elif event == "GUILD_CREATE":
        note_guild(data)
    elif event in ("CHANNEL_CREATE", "CHANNEL_UPDATE", "THREAD_CREATE", "THREAD_UPDATE"):
        if data.get("id") and data.get("guild_id"):
            channel_guild[data["id"]] = data["guild_id"]
    elif event in ("GUILD_MEMBER_ADD", "GUILD_MEMBER_UPDATE"):
        note_member(data.get("guild_id"), data)
    elif event == "GUILD_MEMBERS_CHUNK":
        for mem in data.get("members") or []:
            note_member(data.get("guild_id"), mem)
    return False


def on_response(req, data):
    path = req.oncord_path
    if req.method == "GET" and path.startswith("/channels/") and path.endswith("/messages"):
        for m in data if isinstance(data, list) else []:
            note_message(m)
    return False


def is_listed(ref):
    author, g = authors.get(str(ref.get("message_id")), (None, None))
    if author is None:
        return False
    if author in id_list(SETTINGS.store.userList):
        return True
    g = g or ref.get("guild_id") or channel_guild.get(ref.get("channel_id"))
    wanted = id_list(SETTINGS.store.roleList)
    return bool(g) and any(r in wanted for r in roles.get((g, author)) or [])


def should_mention(ref, holding_shift):
    listed = is_listed(ref)
    exempt = listed if SETTINGS.store.shouldPingListed else not listed
    if SETTINGS.store.inverseShiftReply:
        return holding_shift != exempt
    return not holding_shift and exempt


def on_request(req):
    if req.method != "POST":
        return
    body = outgoing_message(req)
    if not isinstance(body, dict) or not isinstance(body.get("message_reference"), dict):
        return
    if body["message_reference"].get("type", 0) != 0:   # a forward, not a reply
        return
    am = body.get("allowed_mentions")
    if not isinstance(am, dict):
        am = body["allowed_mentions"] = {"parse": ["users", "roles", "everyone"]}
    want = should_mention(body["message_reference"], am.get("replied_user") is False)
    if am.get("replied_user") is not want:
        am["replied_user"] = want
        set_json_body(req, body)
