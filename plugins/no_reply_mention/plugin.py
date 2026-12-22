# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import Recent, define_settings, id_list, outgoing_message, set_json_body

NAME = "NoReplyMention"
DESCRIPTION = "Sends your replies without a ping"
LABEL = "No Reply Ping"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
KEEP = 20000

SETTINGS = define_settings(
    NAME,
    {
        "userList": {
            "type": "string",
            "label": "People",
            "description": "User IDs for the list, separated by commas",
            "default": "",
        },
        "roleList": {
            "type": "string",
            "label": "Roles",
            "description": "Role IDs for the list, separated by commas",
            "default": "",
        },
        "shouldPingListed": {
            "type": "select",
            "label": "Who to ping",
            "description": "Whether the list says who gets a ping or who doesn't",
            "default": True,
            "options": [(False, "Ping everyone except the list"), (True, "Ping just the list")],
        },
        "inverseShiftReply": {
            "type": "bool",
            "label": "Shift pings",
            "description": "Turns the ping on when you hold Shift",
            "default": False,
        },
    },
)

authors = Recent(KEEP)  # message id -> (author id, guild id or None)
roles = {}  # (guild id, user id) -> [role ids]
channel_guild = {}  # channel id -> guild id


def note_message(m, guild_id=None):
    if not isinstance(m, dict) or not m.get("id") or not isinstance(m.get("author"), dict):
        return
    g = m.get("guild_id") or guild_id or channel_guild.get(m.get("channel_id"))
    authors[m["id"]] = (m["author"].get("id"), g)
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


def ids_of_author(ref):
    author, guild = authors.get(str(ref.get("message_id")), (None, None))
    if author is None:
        return set()
    guild = guild or ref.get("guild_id") or channel_guild.get(ref.get("channel_id"))
    return {author, *(roles.get((guild, author)) or ())}


def wants_ping(ref, shift_held):
    store = SETTINGS.store
    listed = not ids_of_author(ref).isdisjoint(id_list(store.userList) | id_list(store.roleList))
    usual = listed == store.shouldPingListed
    if shift_held:  # takes a ping away; gives one only with inverseShiftReply
        return store.inverseShiftReply and not usual
    return usual


def on_request(req):
    if req.method != "POST":
        return
    body = outgoing_message(req)
    if not isinstance(body, dict) or not isinstance(body.get("message_reference"), dict):
        return
    if body["message_reference"].get("type", 0) != 0:  # a forward, not a reply
        return
    am = body.get("allowed_mentions")
    if not isinstance(am, dict):
        am = body["allowed_mentions"] = {"parse": ["users", "roles", "everyone"]}
    want = wants_ping(body["message_reference"], am.get("replied_user") is False)
    if am.get("replied_user") is not want:
        am["replied_user"] = want
        set_json_body(req, body)
