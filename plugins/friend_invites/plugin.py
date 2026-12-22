# SPDX-License-Identifier: GPL-3.0-or-later

from datetime import UTC, datetime

from oncord_api import api, copy_text, menu_update, my_id, user_menu

NAME = "FriendInvites"
DESCRIPTION = "Makes and cancels friend invite links from your own right-click menu"
CATEGORY = "Servers & Members"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False


EVENTS = ("READY", "READY_SUPPLEMENTAL", "MESSAGE_CREATE", "PRESENCE_UPDATE")
shown = {"id": None}


def on_dispatch(event, data):
    if my_id() != shown["id"]:
        before, shown["id"] = shown["id"], my_id()
        menu_update("user", before, shown["id"])
    return False


def unix(when):
    try:
        t = datetime.fromisoformat(str(when).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return "NaN"
    if t.tzinfo is None:
        t = t.replace(tzinfo=UTC)
    return round(t.timestamp())


def created_line(inv):
    return "discord.gg/{} · runs out <t:{}:R> · up to {} uses".format(
        inv.get("code"), unix(inv.get("expires_at")), inv.get("max_uses")
    )


def list_line(inv):
    return "_discord.gg/{}_ · runs out <t:{}:R> · used {} of {}".format(
        inv.get("code"), unix(inv.get("expires_at")), inv.get("uses"), inv.get("max_uses")
    )


def on_command(args):
    cmd = " ".join(args.lower().split())
    if cmd in ("create", "new"):
        status, inv = api("POST", "/users/@me/invites", {})
        return created_line(inv) if status == 200 and isinstance(inv, dict) else f"Couldn't make one ({status})."
    if cmd in ("list", "view"):
        status, invs = api("GET", "/users/@me/invites")
        if status != 200 or not isinstance(invs, list):
            return f"Couldn't get them ({status})."
        return "\n".join(list_line(i) for i in invs) or "No friend invite links are open right now."
    if cmd in ("revoke",):
        status, _ = api("DELETE", "/users/@me/invites")
        return (
            "Every friend invite link is cancelled now." if 200 <= status < 300 else f"Couldn't revoke them ({status})."
        )
    return None


def runs_out(inv):
    """ " It runs out on 25 Dec at 02:00, or after 5 uses.", with what Discord said."""
    when, uses = unix(inv.get("expires_at")), inv.get("max_uses")
    parts = []
    if when != "NaN":
        t = datetime.fromtimestamp(when)
        parts.append("on {} {}".format(t.day, t.strftime("%b at %H:%M")))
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
    return f"Couldn't reach the clipboard. Your new friend invite link is {link}" + "." + runs_out(inv)


def yours(uid):
    return uid == str(my_id())


user_menu(NAME, "make", "Copy New Friend Invite Link", menu_make, icon="Copy", when=yours)
user_menu(NAME, "cancel", "Cancel All Friend Invite Links", lambda _uid, _gid: on_command("revoke"), when=yours)
