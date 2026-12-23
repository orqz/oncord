# SPDX-License-Identifier: GPL-3.0-or-later
"""Decides whether your replies start with the ping on or off.

native.c sets the "@ ON" / "@ OFF" of the reply bar from native-no-reply-mention.txt: the ids of messages whose author
is on the list. Where it can't, the reply is changed when it's sent (allowed_mentions.replied_user); the bar then
keeps saying "@ ON", and replied_user=false counts as "Shift was held". An author we never saw counts as not listed.
"""

import chat_rows
import oncord_guilds
import oncord_native
from oncord_api import Recent, define_settings, id_list, outgoing_message, set_json_body

NAME = "NoReplyMention"
DESCRIPTION = "Starts your replies with the ping off, which you can switch on in the reply bar"
LABEL = "No Reply Ping"
CATEGORY = "Chat"
NATIVE = True
KEEP = 20000
FILE = chat_rows.ChatFile("no-reply-mention")  # message id -> "1": its author is on the list


def _list_changed(_value):
    write_listed()


SETTINGS = define_settings(
    NAME,
    {
        "userList": {
            "type": "string",
            "label": "People",
            "description": "User IDs for the list, separated by commas",
            "default": "",
            "on_change": _list_changed,
        },
        "roleList": {
            "type": "string",
            "label": "Roles",
            "description": "Role IDs for the list, separated by commas",
            "default": "",
            "on_change": _list_changed,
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
            "description": "Turns the ping on when you hold Shift as you click Reply",
            "default": False,
        },
    },
)

authors = Recent(KEEP)  # message id -> (author id, guild id or None)
roles = {}  # (guild id, user id) -> [role ids]
channel_guild = {}  # channel id -> guild id


def list_ids():
    return id_list(SETTINGS.store.userList) | id_list(SETTINGS.store.roleList)


def is_listed(author, guild, ids):
    return author in ids or not ids.isdisjoint(roles.get((guild, author)) or ())


def write_listed():
    """Every message we know by someone on the list, for native.c."""
    ids = list_ids()
    FILE.clear()
    if ids:
        for mid, (author, guild) in list(authors.items()):
            if is_listed(author, guild, ids):
                FILE.set(mid, "1")
    FILE.write()


def tell_native(mid):
    """The same for one new message, before Phoenix gets it."""
    ids = list_ids()
    if FILE.set(mid, "1" if ids and is_listed(*authors[mid], ids) else None):
        FILE.write()


def note_roles(guild, user, new):
    """A member's roles; True if that puts them on the list or takes them off."""
    old = roles.get((guild, user)) or ()
    roles[(guild, user)] = new
    ids = id_list(SETTINGS.store.roleList) if old != new else ()
    return bool(ids) and ids.isdisjoint(old) != ids.isdisjoint(new)


def note_message(m, guild_id=None):
    if not isinstance(m, dict) or not m.get("id") or not isinstance(m.get("author"), dict):
        return
    cid = m.get("channel_id")
    g = m.get("guild_id") or guild_id or channel_guild.get(cid) or (oncord_guilds.channel(cid) or {}).get("guild_id")
    authors[m["id"]] = (m["author"].get("id"), g)
    member = m.get("member")
    if g and isinstance(member, dict) and isinstance(member.get("roles"), list):
        if note_roles(g, m["author"].get("id"), member["roles"]):
            write_listed()
    tell_native(m["id"])


def note_member(g, member):
    """True if it changed who is on the list (note_roles)."""
    if g and isinstance(member, dict) and isinstance(member.get("roles"), list):
        uid = (member.get("user") or {}).get("id") or member.get("user_id")
        if uid:
            return note_roles(g, uid, member["roles"])
    return False


def note_guild(guild):
    if not isinstance(guild, dict) or not guild.get("id"):
        return False
    g = guild["id"]
    for c in (guild.get("channels") or []) + (guild.get("threads") or []):
        if isinstance(c, dict) and c.get("id"):
            channel_guild[c["id"]] = g
    return any([note_member(g, mem) for mem in guild.get("members") or []])


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    changed = False
    if event in ("MESSAGE_CREATE", "MESSAGE_UPDATE"):
        note_message(data)
        if data.get("guild_id") and data.get("channel_id"):
            channel_guild[data["channel_id"]] = data["guild_id"]
    elif event == "READY":
        guilds = data.get("guilds") or []
        for guild in guilds:
            changed |= note_guild(guild)
        for i, mems in enumerate(data.get("merged_members") or []):
            if i < len(guilds) and isinstance(guilds[i], dict):
                for mem in mems or []:
                    changed |= note_member(guilds[i].get("id"), mem)
    elif event == "GUILD_CREATE":
        changed = note_guild(data)
    elif event in ("CHANNEL_CREATE", "CHANNEL_UPDATE", "THREAD_CREATE", "THREAD_UPDATE"):
        if data.get("id") and data.get("guild_id"):
            channel_guild[data["id"]] = data["guild_id"]
    elif event in ("GUILD_MEMBER_ADD", "GUILD_MEMBER_UPDATE"):
        changed = note_member(data.get("guild_id"), data)
    elif event == "GUILD_MEMBERS_CHUNK":
        for mem in data.get("members") or []:
            changed |= note_member(data.get("guild_id"), mem)
    if changed:
        write_listed()
    return False


def on_response(req, data):
    path = req.oncord_path
    if req.method == "GET" and path.startswith("/channels/") and path.endswith("/messages"):
        for m in data if isinstance(data, list) else []:
            note_message(m)
    return False


def wants_ping(ref, shift_held):
    store = SETTINGS.store
    author, guild = authors.get(str(ref.get("message_id")), (None, None))
    guild = guild or ref.get("guild_id") or channel_guild.get(ref.get("channel_id"))
    listed = author is not None and is_listed(author, guild, list_ids())
    usual = listed == store.shouldPingListed
    if shift_held:  # takes a ping away; gives one only with inverseShiftReply
        return store.inverseShiftReply and not usual
    return usual


def on_request(req):
    if req.method != "POST" or oncord_native.plugin_active("no-reply-mention"):
        return  # with native.c the reply bar is right already, also when you switched it by hand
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


FILE.write_when_ready(write_listed)
