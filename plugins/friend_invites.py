from oncord_api import api

NAME = "FriendInvites"
DESCRIPTION = "Create, list and revoke friend invite links (`friendinvites create`)"
ENABLED_BY_DEFAULT = False


def line(inv):
    left = inv.get("max_uses", 0) - inv.get("uses", 0) if inv.get("max_uses") else "unlimited"
    return "https://discord.gg/{} · {} uses left · expires {}".format(
        inv.get("code"), left, (inv.get("expires_at") or "never")[:10])


def on_command(args):
    cmd = args.strip().lower()
    if cmd == "create":
        status, inv = api("POST", "/users/@me/invites", {})
        return line(inv) if status == 200 and isinstance(inv, dict) else "Couldn't make one ({}).".format(status)
    if cmd == "list":
        status, invs = api("GET", "/users/@me/invites")
        if status != 200 or not isinstance(invs, list):
            return "Couldn't get them ({}).".format(status)
        return "\n".join(line(i) for i in invs) or "No friend invites. `friendinvites create` makes one."
    if cmd == "revoke":
        status, _ = api("DELETE", "/users/@me/invites")
        return "All friend invites deleted." if 200 <= status < 300 else "Couldn't delete them ({}).".format(status)
    return None
