# SPDX-License-Identifier: GPL-3.0-or-later
"""Adds "Hide / Show Link Previews" to a message's menu.
Discord allows that on your own messages, and on others' where you can manage messages. Those have it in the menu
itself; for the rest it's under oncord, as a channel can allow it too, and Discord's refusal is passed on."""

import account
import oncord_guilds
from oncord_api import Recent, api, menu_update, message_menu, watch_messages

NAME = "UnsuppressEmbeds"
DESCRIPTION = "Hides the link previews of a message, or brings them back"
CATEGORY = "Chat"
HOW = "Right-click one of your messages that has a link preview"
RESTART_NEEDED = False

EMBED_SUPPRESSED = 1 << 2
MANAGE_MESSAGES = 1 << 13

has_previews = Recent(5000)  # message id -> whether it has embeds, shown or hidden
allowed = Recent(5000)  # message id -> whether it's yours, or in a server where you can manage messages


def snapshots_have_embeds(msg):
    return any(((s or {}).get("message") or {}).get("embeds") for s in msg.get("message_snapshots") or [])


def menu_toggle(cid, mid):
    """Says nothing when it worked: you see the message change."""
    status, data = api("GET", f"/channels/{cid}/messages?limit=1&around={mid}")
    if status != 200:
        return f"Couldn't read that message (Discord said {status or 'nothing'})."
    msg = next((x for x in data or [] if isinstance(x, dict) and str(x.get("id")) == mid), None)
    if not msg:
        return "Couldn't find that message."
    flags = int(msg.get("flags") or 0)
    suppress = not flags & EMBED_SUPPRESSED
    if suppress and not msg.get("embeds") and not snapshots_have_embeds(msg):
        return "That message has no embeds to suppress."
    status, data = api("PATCH", f"/channels/{cid}/messages/{mid}", {"flags": flags ^ EMBED_SUPPRESSED})
    if status == 200:
        return None
    if status == 403:
        return "Discord won't let you: that's someone else's message and you can't manage messages there."
    why = (data or {}).get("message") if isinstance(data, dict) else None
    return f"Discord said {status or 'nothing'}" + (f": {why}" if why else ".")


def note(msg):
    mid = str(msg["id"])
    has_previews[mid] = bool(
        msg.get("embeds") or snapshots_have_embeds(msg) or int(msg.get("flags") or 0) & EMBED_SUPPRESSED
    )
    author = str((msg.get("author") or {}).get("id") or "")
    if author:
        gid = msg.get("guild_id") or (oncord_guilds.channel(str(msg.get("channel_id"))) or {}).get("guild_id")
        mine = author == account.my_id()
        allowed[mid] = mine or bool(gid and oncord_guilds.may(gid, MANAGE_MESSAGES))
    menu_update("message", mid)


EVENTS, on_dispatch, on_response = watch_messages(note)


LABEL_BOTH = "Hide / Show Link Previews"
message_menu(
    NAME,
    "toggle",
    LABEL_BOTH,
    menu_toggle,
    icon="Link",
    when=lambda mid: has_previews.get(mid) and not allowed.get(mid),
)
message_menu(
    NAME,
    "own",
    LABEL_BOTH,
    menu_toggle,
    icon="Link",
    when=lambda mid: has_previews.get(mid) and allowed.get(mid),
    top=True,
)
