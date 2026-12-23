# SPDX-License-Identifier: GPL-3.0-or-later
"""Adds "Hide / Show Link Previews" to a message's menu.
Discord allows that on your own messages, and on others' where you can manage messages; its refusal is
passed on."""

from oncord_api import Recent, api, menu_update, message_menu, watch_messages

NAME = "UnsuppressEmbeds"
DESCRIPTION = "Hides the link previews of a message, or brings them back"
CATEGORY = "Chat"
HOW = "Right-click the message, then oncord"
RESTART_NEEDED = False

EMBED_SUPPRESSED = 1 << 2

has_previews = Recent(5000)  # message id -> whether it has embeds, shown or hidden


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
    menu_update("message", mid)


EVENTS, on_dispatch, on_response = watch_messages(note)


message_menu(
    NAME, "toggle", "Hide / Show Link Previews", menu_toggle, icon="Link", when=lambda mid: has_previews.get(mid)
)
