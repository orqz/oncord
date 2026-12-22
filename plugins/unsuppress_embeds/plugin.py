# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import MESSAGE_LINK, Recent, api, menu_update, message_menu, messages_in

NAME = "UnsuppressEmbeds"
DESCRIPTION = "Hides the link previews of a message, or brings them back"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False

EMBED_SUPPRESSED = 1 << 2
USAGE = "Use: unsuppress <message link> · unsuppress suppress <message link>"


def snapshots_have_embeds(msg):
    return any(((s or {}).get("message") or {}).get("embeds") for s in msg.get("message_snapshots") or [])


def on_command(args):
    m = MESSAGE_LINK.search(args)
    if not m:
        return USAGE if args.strip() else None
    cid, mid = m.group(1), m.group(2)
    return change(cid, mid, args.split()[0].lower() == "suppress")


def change(cid, mid, suppress=None):
    status, data = api("GET", f"/channels/{cid}/messages?limit=1&around={mid}")
    if status != 200:
        return f"Couldn't read that message (Discord said {status or 'nothing'})."
    msg = next((x for x in data or [] if isinstance(x, dict) and str(x.get("id")) == mid), None)
    if not msg:
        return "Couldn't find that message."
    flags = int(msg.get("flags") or 0)
    is_suppressed = bool(flags & EMBED_SUPPRESSED)
    if suppress is None:
        suppress = not is_suppressed
    if suppress == is_suppressed:
        return "Its embeds are already suppressed." if suppress else "Its embeds aren't suppressed."
    if suppress and not msg.get("embeds") and not snapshots_have_embeds(msg):
        return "That message has no embeds to suppress."
    new = flags | EMBED_SUPPRESSED if suppress else flags & ~EMBED_SUPPRESSED
    status, data = api("PATCH", f"/channels/{cid}/messages/{mid}", {"flags": new})
    if status == 200:
        return "Embeds suppressed." if suppress else "Embeds unsuppressed."
    if status == 403:
        return "Discord won't let you: that's someone else's message and you can't manage messages there."
    why = (data or {}).get("message") if isinstance(data, dict) else None
    return f"Discord said {status or 'nothing'}" + (f": {why}" if why else ".")


KEEP = 5000
has_previews = Recent(KEEP)


def menu_toggle(cid, mid):
    """Says nothing when it worked: you see the message change."""
    answer = change(cid, mid)
    return None if answer in ("Embeds suppressed.", "Embeds unsuppressed.") else answer


def note(msg):
    mid = str(msg["id"])
    has_previews[mid] = bool(
        msg.get("embeds") or snapshots_have_embeds(msg) or int(msg.get("flags") or 0) & EMBED_SUPPRESSED
    )
    menu_update("message", mid)


def on_dispatch(event, data):
    for msg in messages_in(event, data):
        note(msg)
    return False


def on_response(req, data):
    for msg in messages_in(data=data, path=getattr(req, "oncord_path", "")):
        note(msg)
    return False


message_menu(
    NAME, "toggle", "Hide / Show Link Previews", menu_toggle, icon="Link", when=lambda mid: has_previews.get(mid)
)
