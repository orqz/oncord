# SPDX-License-Identifier: GPL-3.0-or-later
"""Lets a DM ping for its first unread message only, until you read it.

Phoenix gets each further message with the SUPPRESS_NOTIFICATIONS flag (what @silent sends). It draws a bell on those,
so once the DM is read each is sent to Phoenix again with its own flags. Your phone pings as before.
"""

import re

from account import me
from oncord_api import SUPPRESS_NOTIFICATIONS, define_settings, id_number, send_event

NAME = "OnePingPerDM"
DESCRIPTION = "Pings once per DM until you read it"
CATEGORY = "Chat"

SETTINGS = define_settings(
    NAME,
    {
        "channelToAffect": {
            "type": "select",
            "label": "Where",
            "description": "Which DMs ping only once",
            "default": "both_dms",
            "options": [("both_dms", "Both"), ("user_dm", "User DMs"), ("group_dm", "Group DMs")],
        },
        "allowMentions": {
            "type": "bool",
            "label": "Allow mentions",
            "description": "Pings for every mention of you",
            "default": False,
        },
        "allowEveryone": {
            "type": "bool",
            "label": "Allow @everyone",
            "description": "Pings for every @everyone and @here in groups",
            "default": False,
        },
    },
)

DM, GROUP_DM = 1, 3
ACK = re.compile(r"^/channels/([^/]+)/messages/([^/]+)/ack$")

types = {}  # channel id -> channel type, for DMs
newest = {}  # DM id -> newest message id
read = {}  # DM id -> last read message id
quiet = {}  # DM id -> [messages we made quiet, as Discord sent them]


def unread(cid):
    return id_number(newest.get(cid)) > id_number(read.get(cid))


def affected(cid, kind):
    want = SETTINGS.store.channelToAffect
    kind = kind or types.get(cid)
    if kind not in (DM, GROUP_DM):
        return False
    return want == "both_dms" or (want == "user_dm") == (kind == DM)


def is_read(cid, mid):
    """The DM is read up to mid: give the quiet messages their flags back."""
    if id_number(mid) >= id_number(read.get(cid)):
        read[cid] = str(mid)
    if unread(cid):
        return
    for msg in quiet.pop(cid, []):
        send_event("MESSAGE_UPDATE", msg)


def note_dms(channels):
    for c in channels or []:
        if isinstance(c, dict) and c.get("id") and c.get("type") in (DM, GROUP_DM):
            types[c["id"]] = c["type"]
            if c.get("last_message_id"):
                newest[c["id"]] = c["last_message_id"]
                read.setdefault(c["id"], c["last_message_id"])  # no read state: count it read


def note_read_states(rs):
    entries = rs.get("entries") if isinstance(rs, dict) else rs
    for e in entries or []:
        if isinstance(e, dict) and e.get("id") in types and e.get("read_state_type", 0) == 0:
            read[e["id"]] = e.get("last_message_id") or "0"


def on_request(req):
    m = ACK.match(req.oncord_path) if req.method == "POST" else None
    if m:
        is_read(m.group(1), m.group(2))


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event == "READY":
        note_dms(data.get("private_channels"))
        note_read_states(data.get("read_state"))
    elif event == "READY_SUPPLEMENTAL":
        note_read_states(data.get("read_state"))
    elif event in ("CHANNEL_CREATE", "CHANNEL_UPDATE"):
        note_dms([data])
    elif event == "MESSAGE_ACK" and data.get("channel_id"):
        is_read(data["channel_id"], data.get("message_id"))
    elif event == "MESSAGE_CREATE" and data.get("channel_id") and not data.get("guild_id"):
        return on_message(data)
    return False


def on_message(msg):
    cid, mine = msg["channel_id"], me.get("id")
    if msg.get("channel_type") in (DM, GROUP_DM):
        types.setdefault(cid, msg["channel_type"])
    if (msg.get("author") or {}).get("id") == mine:
        newest[cid] = msg.get("id")
        is_read(cid, msg.get("id"))  # writing in it reads it
        return False
    was_unread = unread(cid)
    newest[cid] = msg.get("id")
    if not was_unread or not affected(cid, msg.get("channel_type")):
        return False
    flags = msg.get("flags") or 0
    if flags & SUPPRESS_NOTIFICATIONS:
        return False
    s = SETTINGS.store
    if s.allowMentions and any(isinstance(u, dict) and u.get("id") == mine for u in msg.get("mentions") or []):
        return False
    if s.allowEveryone and msg.get("mention_everyone"):
        return False
    quiet.setdefault(cid, []).append(dict(msg))
    msg["flags"] = flags | SUPPRESS_NOTIFICATIONS
    return True
