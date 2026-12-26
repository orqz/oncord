# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes, lists and cancels friend invite links, with / commands or from your own right-click menu."""

from datetime import datetime

import dialogs
from oncord_api import SlashCommand, api, copy_text, my_id, notify, user_menu

NAME = "FriendInvites"
DESCRIPTION = "Makes, lists and cancels links that add you as a friend"
CATEGORY = "Servers & Members"
HOW = "Type /create friend invite, or right-click yourself"
NATIVE = True
PARTLY_NATIVE = True
RESTART_NEEDED = False


def expires(inv):
    try:
        t = datetime.fromisoformat(inv.get("expires_at")).astimezone()
        return f"on {t.day} {t:%b at %H:%M}"
    except (TypeError, ValueError):
        return ""  # it doesn't say


def runs_out(inv):
    """ " It runs out on 25 Dec at 02:00, or after 5 uses.", with what Discord said."""
    parts = [expires(inv)] if expires(inv) else []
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


def used(inv):
    """ "Used 0 of 5 times, runs out on 25 Dec at 02:00" """
    uses, most = inv.get("uses") or 0, inv.get("max_uses")
    text = f"Used {uses} of {most} times" if most else f"Used {uses} time{'' if uses == 1 else 's'}"
    return text + (f", runs out {expires(inv)}" if expires(inv) else "")


def menu_view(_uid, _gid):
    status, invites = api("GET", "/users/@me/invites")
    if status != 200 or not isinstance(invites, list):
        return "Couldn't read your friend invite links ({}).".format(status or "no answer")
    rows = [(f"discord.gg/{i['code']}", used(i)) for i in invites if isinstance(i, dict) and i.get("code")]
    if not rows:
        return "You have no friend invite links."
    newest = [(f"Copy {link}", f"copy https://{link}") for link, _ in rows[:4]]
    if dialogs.show(NAME, "Friend Invite Links", fields=rows, buttons=newest):
        return None
    return " · ".join(f"{link}: {text}" for link, text in rows)


def on_command(args):
    what, _, link = args.partition(" ")
    if what == "copy":
        notify(f"Copied: {link}" if copy_text(link) else link)


def menu_cancel(_uid, _gid):
    status, _ = api("DELETE", "/users/@me/invites")
    if 200 <= status < 300:
        return "Every friend invite link is cancelled now."
    return f"Couldn't revoke them ({status})."


def slash_commands():
    return [
        SlashCommand("create friend invite", "Makes a link that adds you as a friend", lambda _c, _v: menu_make(0, 0)),
        SlashCommand("view friend invites", "Shows your friend invite links", lambda _c, _v: menu_view(0, 0)),
        SlashCommand(
            "revoke friend invites", "Cancels all of your friend invite links", lambda _c, _v: menu_cancel(0, 0)
        ),
    ]


def yours(uid):
    return uid == str(my_id())


user_menu(NAME, "make", "Copy New Friend Invite Link", menu_make, when=yours)
user_menu(NAME, "view", "Show Friend Invite Links", menu_view, when=yours)
user_menu(NAME, "cancel", "Cancel All Friend Invite Links", menu_cancel, when=yours)
