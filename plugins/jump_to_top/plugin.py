# SPDX-License-Identifier: GPL-3.0-or-later

import re

from oncord_api import OpenedChannel, api, copy_text, message_menu

NAME = "JumpToTop"
DESCRIPTION = "Copies a link to the first message of a channel"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False

LINK = re.compile(r"discord(?:app)?\.com/channels/(\d+|@me)/(\d+)")
ID = re.compile(r"(\d+)")
opened = OpenedChannel()
guild_of = {}


def on_request(req):
    opened.note(req)


def on_dispatch(event, data):
    if event in ("MESSAGE_CREATE", "CHANNEL_CREATE", "CHANNEL_UPDATE") and isinstance(data, dict):
        cid = data.get("channel_id") if event == "MESSAGE_CREATE" else data.get("id")
        if cid and data.get("guild_id"):
            guild_of[str(cid)] = str(data["guild_id"])
    elif event == "GUILD_CREATE" and isinstance(data, dict):
        for c in data.get("channels") or []:
            if isinstance(c, dict) and c.get("id"):
                guild_of[str(c["id"])] = str(data.get("id"))
    return False


def on_command(args):
    args = args or ""
    m = LINK.search(args)
    gid = None
    if m:
        gid, cid = (None if m.group(1) == "@me" else m.group(1)), m.group(2)
    else:
        m = ID.search(args)
        cid = m.group(1) if m else opened.id
    if not cid:
        return "Use: jumptotop <channel id or link> (or open a channel first)"
    return first_link(cid, gid)


def first_link(cid, gid=None):
    gid = gid or guild_of.get(cid)
    if gid is None:
        status, ch = api("GET", f"/channels/{cid}")
        if status == 200 and isinstance(ch, dict):
            gid = ch.get("guild_id")
            if ch.get("type") in (15, 16):
                return "Forum and media channels have no first message to jump to."
        elif status in (403, 404):
            return f"Can't see channel {cid} ({status})."
    first = cid
    status, msgs = api("GET", f"/channels/{cid}/messages?after=0&limit=1")
    if status == 200 and isinstance(msgs, list) and msgs and isinstance(msgs[0], dict) and msgs[0].get("id"):
        first = msgs[0]["id"]
    return f"First message of <#{cid}>: https://discord.com/channels/{gid or '@me'}/{cid}/{first}"


def menu_top(cid, mid):
    answer = first_link(cid)
    link = answer.rsplit(" ", 1)[-1]
    if not link.startswith("https://"):
        return answer
    return "Copied the link to this channel's first message." if copy_text(link) else "Couldn't reach the clipboard."


message_menu(NAME, "top", "Copy Link to First Message", menu_top, icon="ArrowLargeUp")
