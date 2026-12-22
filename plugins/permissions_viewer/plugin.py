# SPDX-License-Identifier: GPL-3.0-or-later

import re

from oncord_api import ServerNames, api, copy_text, define_settings, known_user, my_id, user_menu, who

NAME = "PermissionsViewer"
DESCRIPTION = "Copies a list of someone's permissions and the roles that give them"
CATEGORY = "Servers & Members"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "permissionsSortOrder": {
            "type": "select",
            "label": "Order",
            "description": "Which role is named first",
            "default": 0,
            "options": [(0, "Highest Role"), (1, "Lowest Role")],
        },
    },
)

# bit -> the name Discord's permission settings show
PERMISSIONS = {
    0: "Create Invite",
    1: "Kick, Approve, and Reject Members",
    2: "Ban Members",
    3: "Administrator",
    4: "Manage Channels",
    5: "Manage Server",
    6: "Add Reactions",
    7: "View Audit Log",
    8: "Priority Speaker",
    9: "Video",
    10: "View Channels",
    11: "Send Messages and Create Posts",
    12: "Send Text-to-Speech Messages",
    13: "Manage Messages",
    14: "Embed Links",
    15: "Attach Files",
    16: "Read Message History",
    17: "Mention @everyone, @here, and All Roles",
    18: "Use External Emoji",
    19: "View Server Insights",
    20: "Connect",
    21: "Speak",
    22: "Mute Members",
    23: "Deafen Members",
    24: "Move Members",
    25: "Use Voice Activity",
    26: "Change Nickname",
    27: "Manage Nicknames",
    28: "Manage Roles",
    29: "Manage Webhooks",
    30: "Manage Expressions",
    31: "Use Application Commands",
    32: "Request to Speak",
    33: "Manage Events",
    34: "Manage Threads and Posts",
    35: "Create Public Threads",
    36: "Create Private Threads",
    37: "Use External Stickers",
    38: "Send Messages in Threads and Posts",
    39: "Use Activities",
    40: "Timeout Members",
    41: "View Server Subscription Insights",
    42: "Use Soundboard",
    43: "Create Expressions",
    44: "Create Events",
    45: "Use External Sounds",
    46: "Send Voice Messages",
    49: "Create Polls",
    50: "Use External Apps",
    51: "Pin Messages",
    52: "Bypass Slowmode",
}
ADMINISTRATOR = 1 << 3
VIEW_CHANNEL = 1 << 10
ALL = sum(1 << b for b in PERMISSIONS)
USER = re.compile(r"^<@!?(\d+)>$")
CHANNEL = re.compile(r"^<#(\d+)>$")
names = ServerNames()
EVENTS = names.EVENTS


def on_dispatch(event, data):
    return names.on_dispatch(event, data)


def parse(args):
    words = args.split()
    user = channel = bare = None
    while len(words) > 1:
        w = words[-1]
        if CHANNEL.match(w):
            channel = CHANNEL.match(w).group(1)
        elif len(words) > 2 and words[-2].lower() == "channel" and w.isdigit():
            channel = w
            words.pop()
        elif USER.match(w) and user is None:
            user = USER.match(w).group(1)
        elif w.isdigit() and user is None and bare is None:
            bare = w
        else:
            break
        words.pop()
    return " ".join(words), user, channel, bare


def bits(value):
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def overwrite(perms, ow):
    return (perms & ~bits(ow.get("deny"))) | bits(ow.get("allow"))


def compute(g, member_roles, uid, channel=None):
    gid = g.get("id")
    if uid == g.get("owner_id"):
        return ALL, "server owner"
    roles = {r.get("id"): r for r in g.get("roles") or [] if isinstance(r, dict)}
    perms = bits((roles.get(gid) or {}).get("permissions"))
    for rid in member_roles:
        perms |= bits((roles.get(rid) or {}).get("permissions"))
    if perms & ADMINISTRATOR:
        return ALL, "Administrator"
    if channel is not None:
        ows = [o for o in channel.get("permission_overwrites") or [] if isinstance(o, dict)]
        for o in ows:
            if o.get("id") == gid:
                perms = overwrite(perms, o)
        allow = deny = 0
        for o in ows:
            if str(o.get("type")) in ("0", "role") and o.get("id") in member_roles:
                allow |= bits(o.get("allow"))
                deny |= bits(o.get("deny"))
        perms = (perms & ~deny) | allow
        for o in ows:
            if str(o.get("type")) in ("1", "member") and o.get("id") == uid:
                perms = overwrite(perms, o)
        if not perms & VIEW_CHANNEL:
            return 0, None
    return perms, None


def sorted_roles(g, member_roles):
    """Their roles plus @everyone, highest first."""
    gid = g.get("id")
    mine = [
        r for r in g.get("roles") or [] if isinstance(r, dict) and (r.get("id") == gid or r.get("id") in member_roles)
    ]
    return sorted(mine, key=lambda r: (r.get("position") or 0, r.get("id") == gid), reverse=True)


def role_name(g, r):
    return "@everyone" if r.get("id") == g.get("id") else (r.get("name") or r.get("id"))


def on_command(args):
    if not args.strip():
        return None
    text, user, chan, bare = parse(args)
    found = names.find(text)
    if bare and not text.isdigit() and names.find(text + " " + bare):
        found, bare = names.find(text + " " + bare), None
    if len(found) != 1:
        return names.not_one(found)
    gid = found[0]
    status, g = api("GET", f"/guilds/{gid}")
    if status != 200 or not isinstance(g, dict):
        return f"Couldn't read the server ({status})."
    g.setdefault("id", gid)
    uid = user or bare or my_id()
    if not uid:
        return "I don't know who you are yet: wait for Discord to connect."
    status, member = api("GET", f"/guilds/{gid}/members/{uid}")
    if status == 404 and bare and not user and not chan:
        cs, ch = api("GET", f"/channels/{bare}")
        if cs == 200 and isinstance(ch, dict) and ch.get("guild_id") == gid:
            chan, uid = bare, my_id()
            status, member = api("GET", f"/guilds/{gid}/members/{uid}")
    if status != 200 or not isinstance(member, dict):
        return f"<@{uid}> isn't in that server." if status == 404 else f"Couldn't read the member ({status})."
    channel = None
    if chan:
        cs, channel = api("GET", f"/channels/{chan}")
        if cs != 200 or not isinstance(channel, dict) or channel.get("guild_id") not in (None, gid):
            return f"Couldn't read that channel in this server ({cs})."

    member_roles = [str(r) for r in member.get("roles") or []]
    roles = sorted_roles(g, member_roles)
    perms, why = compute(g, member_roles, uid, channel)
    where = "**{}**".format(g.get("name") or names.get(gid, gid))
    if channel is not None:
        where += f" in <#{chan}>"
    lines = [f"Permissions of <@{uid}> in {where}"]
    lines.append("**Roles ({}):** {}".format(len(roles), ", ".join(role_name(g, r) for r in roles)))
    if why:
        lines.append(f"**Every permission** ({why})")
        return "\n".join(lines)
    if not perms:
        lines.append("No permissions here" + (" (can't see this channel)." if channel is not None else "."))
        return "\n".join(lines)
    order = roles if SETTINGS.store.permissionsSortOrder == 0 else list(reversed(roles))
    rows = []
    for b, label in sorted(PERMISSIONS.items()):
        if not perms & (1 << b):
            continue
        giver = next((r for r in order if bits(r.get("permissions")) & (1 << b)), None)
        rows.append("- {}{}".format(label, f" ({role_name(g, giver)})" if giver else " (overwrite)"))
    lines.append(f"**Permissions ({len(rows)}):**")
    return "\n".join(lines + rows)


def menu_copy(uid, gid):
    if not gid:
        return "Permissions belong to a server: use it on someone in one."
    text = on_command(f"{gid} <@{uid}>")
    if "**Roles (" not in text:
        return text.replace(f"<@{uid}>", "That person")
    person = known_user(uid)
    name = who(person) if person else uid
    text = text.replace(f"<@{uid}>", name).replace("**", "")
    if not copy_text(text):
        return "Couldn't reach the clipboard."
    if "Every permission" in text:
        return f"{name} has every permission here. Copied the list of roles."
    return "Copied: {} has {} permissions here.".format(name, sum(line.startswith("- ") for line in text.split("\n")))


user_menu(NAME, "copy", "Copy Permissions", menu_copy)
