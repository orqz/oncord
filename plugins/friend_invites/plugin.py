# SPDX-License-Identifier: GPL-3.0-or-later

from datetime import datetime

from oncord_api import api, copy_text, menu_update, my_id, user_menu

NAME = "FriendInvites"
DESCRIPTION = "Makes and cancels friend invite links from your own right-click menu"
CATEGORY = "Servers & Members"
RESTART_NEEDED = False

EVENTS = ("READY", "READY_SUPPLEMENTAL", "MESSAGE_CREATE", "PRESENCE_UPDATE")
shown = {"id": None}


def on_dispatch(event, data):
    if my_id() != shown["id"]:
        before, shown["id"] = shown["id"], my_id()
        menu_update("user", before, shown["id"])
    return False


def runs_out(inv):
    """ " It runs out on 25 Dec at 02:00, or after 5 uses.", with what Discord said."""
    parts = []
    try:
        t = datetime.fromisoformat(inv.get("expires_at")).astimezone()
        parts.append(f"on {t.day} {t:%b at %H:%M}")
    except (TypeError, ValueError):
        pass  # it doesn't say
    uses = inv.get("max_uses")
    if uses:
        parts.append("after {} use{}".format(uses, "" if uses == 1 else "s"))
    return " It runs out {}.".format(", or ".join(parts)) if parts else ""


def menu_make(_uid, _gid):
    status, inv = api("POST", "/users/@me/invites", {})
    if status != 200 or not isinstance(inv, dict) or not inv.get("code"):
        return "Couldn't make a friend invite link ({}).".format(status or "no answer")
    link = "https://discord.gg/{}".format(inv["code"])
    if copy_text(link):
        return "Copied a new friend invite link." + runs_out(inv)
    return f"Couldn't reach the clipboard. Your new friend invite link is {link}." + runs_out(inv)


def menu_cancel(_uid, _gid):
    status, _ = api("DELETE", "/users/@me/invites")
    if 200 <= status < 300:
        return "Every friend invite link is cancelled now."
    return f"Couldn't revoke them ({status})."


def yours(uid):
    return uid == str(my_id())


user_menu(NAME, "make", "Copy New Friend Invite Link", menu_make, icon="Copy", when=yours)
user_menu(NAME, "cancel", "Cancel All Friend Invite Links", menu_cancel, when=yours)
