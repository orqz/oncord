# SPDX-License-Identifier: GPL-3.0-or-later
"""A button at the top of a channel that jumps to its first message (native.c), and a menu entry
that copies a link to it.
If Discord won't say which message is first, the link has the channel's own id: nothing in it is older."""

from oncord_api import api, copy_text, message_menu

NAME = "JumpToTop"
DESCRIPTION = "Adds a button at the top of a channel that jumps to its first message"
CATEGORY = "Chat"
NATIVE = True  # the button at the top of a channel
PARTLY_NATIVE = True
RESTART_NEEDED = False
HOW = None

guild_of = {}  # channel id -> server id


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


def first_link(cid):
    """(link to the channel's first message, None) or (None, why there's none)."""
    gid = guild_of.get(cid)
    if gid is None:
        status, ch = api("GET", f"/channels/{cid}")
        if status == 200 and isinstance(ch, dict):
            gid = ch.get("guild_id")
            if ch.get("type") in (15, 16):
                return None, "Forum and media channels have no first message to jump to."
        elif status in (403, 404):
            return None, f"Can't see channel {cid} ({status})."
    first = cid
    status, msgs = api("GET", f"/channels/{cid}/messages?after=0&limit=1")
    if status == 200 and isinstance(msgs, list) and msgs and isinstance(msgs[0], dict) and msgs[0].get("id"):
        first = msgs[0]["id"]
    return f"https://discord.com/channels/{gid or '@me'}/{cid}/{first}", None


def copy_first(cid, _mid):
    link, problem = first_link(cid)
    if problem:
        return problem
    return "Copied the link to this channel's first message." if copy_text(link) else "Couldn't reach the clipboard."


message_menu(NAME, "top", "Copy Link to First Message", copy_first, icon="ArrowLargeUp")
