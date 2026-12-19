from datetime import datetime, timezone

from oncord_api import api

NAME = "FriendInvites"
DESCRIPTION = ("Create and manage friend invite links via slash commands "
               "(/create friend invite, /view friend invites, /revoke friend invites).")
ENABLED_BY_DEFAULT = False


def unix(when):
    try:
        t = datetime.fromisoformat(str(when).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return "NaN"
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return round(t.timestamp())


def created_line(inv):
    return "discord.gg/{} · Expires: <t:{}:R> · Max uses: `{}`".format(
        inv.get("code"), unix(inv.get("expires_at")), inv.get("max_uses"))


def list_line(inv):
    return "_discord.gg/{}_ · Expires: <t:{}:R> · Times used: `{}/{}`".format(
        inv.get("code"), unix(inv.get("expires_at")), inv.get("uses"), inv.get("max_uses"))


def on_command(args):
    cmd = " ".join(args.lower().split())
    if cmd in ("create", "create friend invite"):
        status, inv = api("POST", "/users/@me/invites", {})
        return created_line(inv) if status == 200 and isinstance(inv, dict) else "Couldn't make one ({}).".format(status)
    if cmd in ("list", "view", "view friend invites"):
        status, invs = api("GET", "/users/@me/invites")
        if status != 200 or not isinstance(invs, list):
            return "Couldn't get them ({}).".format(status)
        return "\n".join(list_line(i) for i in invs) or "You have no active friend invites!"
    if cmd in ("revoke", "revoke friend invites"):
        status, _ = api("DELETE", "/users/@me/invites")
        return "All friend invites have been revoked." if 200 <= status < 300 else "Couldn't revoke them ({}).".format(status)
    return None
