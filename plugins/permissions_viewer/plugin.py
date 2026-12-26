# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows someone's permissions in their profile, and what each role gives. Next to each permission is the highest role
that gives it, or the lowest with permissionsSortOrder. Channel overwrites and timeouts aren't counted."""

import threading

import dialogs
import oncord_guilds
import profile_lines
from oncord_api import (
    SlashCommand,
    api,
    copy_text,
    define_settings,
    known_user,
    server_menu,
    user_action,
    user_menu,
    who,
)

NAME = "PermissionsViewer"
DESCRIPTION = "Shows the permissions of people, roles and channels"
CATEGORY = "Servers & Members"
HOW = "Open a profile, a person's or server's menu, or /permissions"
RESTART_NEEDED = False
NATIVE = True
PARTLY_NATIVE = True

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
ALL = sum(1 << b for b in PERMISSIONS)


def bits(value):
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def compute(g, member_roles, uid):
    """(permission bits, why it's every one of them or None)."""
    if uid == g.get("owner_id"):
        return ALL, "server owner"
    perms = 0
    for r in g.get("roles") or []:
        if r.get("id") == g.get("id") or r.get("id") in member_roles:  # @everyone has the server's id
            perms |= bits(r.get("permissions"))
    if perms & ADMINISTRATOR:
        return ALL, "Administrator"
    return perms, None


def sorted_roles(g, member_roles):
    """With @everyone, highest first."""
    gid = g.get("id")
    mine = [r for r in g.get("roles") or [] if r.get("id") == gid or r.get("id") in member_roles]
    return sorted(mine, key=lambda r: (r.get("position") or 0, r.get("id") == gid), reverse=True)


def role_name(g, r):
    return "@everyone" if r.get("id") == g.get("id") else (r.get("name") or r.get("id"))


def permission_rows(g, roles, perms):
    order = roles if SETTINGS.store.permissionsSortOrder == 0 else roles[::-1]
    rows = []
    for b, label in PERMISSIONS.items():
        if perms & (1 << b):
            giver = next(r for r in order if bits(r.get("permissions")) & (1 << b))
            rows.append(f"- {label} ({role_name(g, giver)})")
    return rows


FIRST = 6  # before "+12 more"
sections = profile_lines.Sections("permissions")
seen = {}  # (person, server) -> their role ids, from the last profile answers


def labels(g, member_roles, uid):
    """First what not everyone can do."""
    perms, why = compute(g, member_roles, uid)
    if why:
        return [profile_lines.item("Everything ({})".format("owner" if uid == g.get("owner_id") else why))]
    roles = sorted_roles(g, member_roles)
    order = roles if SETTINGS.store.permissionsSortOrder == 0 else roles[::-1]
    everyone = next((bits(r.get("permissions")) for r in roles if r.get("id") == g.get("id")), 0)
    found = []
    for b, label in sorted(PERMISSIONS.items(), key=lambda p: bool(everyone & (1 << p[0]))):
        if perms & (1 << b):
            giver = next(r for r in order if bits(r.get("permissions")) & (1 << b))
            found.append(profile_lines.item(label, colour=giver.get("color") or 0x99AAB5))
    return found


def show(uid, gid, g=None):
    """Without the server's roles it is a button that asks Discord for them."""
    member_roles = seen[uid, gid]
    g = g or oncord_guilds.guild(gid)
    if g and g.get("roles_known", True) and g.get("roles"):
        roles = g["roles"]
        g = dict(g, roles=list(roles.values()) if isinstance(roles, dict) else roles)
        sections.set(uid, gid, profile_lines.LABELS, "Permissions", labels(g, member_roles, uid), first=FIRST)
    else:
        ask = profile_lines.item("Show Permissions", command=f"show {uid} {gid}")
        sections.set(uid, gid, profile_lines.BUTTONS, "Permissions", [ask])


def on_response(req, data):
    opened = profile_lines.opened(req, data)
    member = data.get("guild_member") if opened else None
    if opened and opened[1] and isinstance(member, dict):
        while len(seen) >= profile_lines.KEEP:
            seen.pop(next(iter(seen)))
        seen[opened] = [str(r) for r in member.get("roles") or []]
        show(*opened)
    return False


@user_action
def fetch(uid, gid):
    status, g = api("GET", f"/guilds/{gid}")
    if status == 200 and isinstance(g, dict):
        show(uid, gid, g)


def on_command(args):
    what, uid, gid = (args.split(" ") + ["", ""])[:3]
    if what == "roles":  # uid is a server's id here
        threading.Thread(
            target=user_action(page_of), args=(uid, int(gid or 0)), daemon=True, name="oncord-roles"
        ).start()
    elif what == "show" and (uid, gid) in seen:
        threading.Thread(target=fetch, args=(uid, gid), daemon=True, name="oncord-permissions").start()


def menu_copy(uid, gid):
    if not gid:
        return "Permissions belong to a server: use it on someone in one."
    status, g = api("GET", f"/guilds/{gid}")
    if status != 200 or not isinstance(g, dict):
        return f"Couldn't read the server ({status})."
    status, member = api("GET", f"/guilds/{gid}/members/{uid}")
    if status == 404:
        return "That person isn't in that server."
    if status != 200 or not isinstance(member, dict):
        return f"Couldn't read the member ({status})."

    person = known_user(uid)
    name = who(person) if person else uid
    member_roles = member.get("roles") or []
    roles = sorted_roles(g, member_roles)
    perms, why = compute(g, member_roles, uid)
    lines = [
        "Permissions of {} in {}".format(name, g.get("name") or gid),
        "Roles ({}): {}".format(len(roles), ", ".join(role_name(g, r) for r in roles)),
    ]
    rows = []
    if why:
        lines.append(f"Every permission ({why})")
    elif not perms:
        lines.append("No permissions here.")
    else:
        rows = permission_rows(g, roles, perms)
        lines += [f"Permissions ({len(rows)}):", *rows]
    if not copy_text("\n".join(lines)):
        return "Couldn't reach the clipboard."
    if why:
        return f"{name} has every permission here. Copied the list of roles."
    return f"Copied: {name} has {len(rows)} permissions here."


ROWS = dialogs.MAX_ROWS


def names_of(value):
    return " · ".join(label for b, label in PERMISSIONS.items() if value & (1 << b))


def role_row(g, r, everyone):
    """What a role gives that not everybody has."""
    own = bits(r.get("permissions"))
    if r.get("id") == g.get("id"):
        text = names_of(own) or "Nothing"
    elif own & ADMINISTRATOR:
        text = "Everything (Administrator)"
    else:
        text = names_of(own & ~everyone) or "Nothing more than @everyone"
    return "", role_name(g, r), "", text


def role_rows(g, roles):
    everyone = next((bits(r.get("permissions")) for r in g.get("roles") or [] if r.get("id") == g.get("id")), 0)
    return [role_row(g, r, everyone) for r in roles]


def page_of(gid, page=0):
    status, g = api("GET", f"/guilds/{gid}")
    if status != 200 or not isinstance(g, dict):
        return f"Couldn't read the server ({status})."
    rows = role_rows(g, sorted_roles(g, {r.get("id") for r in g.get("roles") or []}))
    pages = -(-len(rows) // ROWS)
    page = min(max(page, 0), pages - 1)
    buttons = [("Previous", f"roles {gid} {page - 1}")] if page else []
    buttons += [("Next", f"roles {gid} {page + 1}")] if page + 1 < pages else []
    text = f"{len(rows)} roles" + (f", page {page + 1} of {pages}" if pages > 1 else "")
    title = f"Roles of {g.get('name') or gid}"
    if dialogs.show(NAME, title, text, rows=rows[page * ROWS :][:ROWS], buttons=buttons, place=f"{gid} {page}"):
        return None
    return NO_WINDOW


NO_WINDOW = "oncord can't draw a window in this Discord."


def menu_view(uid, gid):
    if not gid:
        return "Permissions belong to a server: use it on someone in one."
    status, g = api("GET", f"/guilds/{gid}")
    status, member = api("GET", f"/guilds/{gid}/members/{uid}") if status == 200 else (status, None)
    if status != 200 or not isinstance(g, dict) or not isinstance(member, dict):
        return f"Couldn't read their roles ({status})."
    person = known_user(uid)
    rows = role_rows(g, sorted_roles(g, member.get("roles") or []))[:ROWS]
    text = "Owns this server, so has every permission" if uid == g.get("owner_id") else ""
    if dialogs.show(NAME, f"Permissions of {who(person) if person else uid}", text, rows=rows, place=f"{gid} {uid}"):
        return None
    return NO_WINDOW


def overwrite_row(roles, gid, o):
    """A row, and where it goes: roles first, the highest on top."""
    oid = str(o.get("id"))
    if o.get("type") in (1, "1", "member"):
        person = known_user(oid)
        kind, name, place = "Person", who(person) if person else oid, 1
    else:
        role = roles.get(oid) or {}
        kind, name = "", "@everyone" if oid == gid else role.get("name") or oid
        place = -(role.get("position") or 0) - (oid != gid)
    parts = [("Allowed", names_of(bits(o.get("allow")))), ("Denied", names_of(bits(o.get("deny"))))]
    text = ". ".join(f"{what}: {names}" for what, names in parts if names)
    return place, name, kind, text


def view_channel(cid, _values=None):
    status, c = api("GET", f"/channels/{cid}")
    if status != 200 or not isinstance(c, dict):
        return f"Couldn't read the channel ({status})."
    gid = str(c.get("guild_id") or "")
    if not gid:
        return "Permissions belong to a server: use it in a channel of one."
    roles = oncord_guilds.roles(gid, ask=True)
    rows = [overwrite_row(roles, gid, o) for o in c.get("permission_overwrites") or [] if isinstance(o, dict)]
    rows = sorted((r for r in rows if r[3]), key=lambda r: r[0])
    if not rows:
        return "This channel changes nothing: everyone has what their roles give them."
    more = f"The first {ROWS} of {len(rows)}. " if len(rows) > ROWS else ""
    text = more + "What this channel changes for roles and people"
    if dialogs.show(NAME, f"Permissions in #{c.get('name') or cid}", text, rows=[("", *r[1:]) for r in rows[:ROWS]]):
        return None
    return NO_WINDOW


def slash_commands():
    return [SlashCommand("permissions", "Shows what this channel allows and denies", view_channel)]


user_menu(NAME, "copy", "Copy Permissions", menu_copy)
user_menu(NAME, "view", "View Permissions", menu_view)
server_menu(NAME, "view", "View Permissions", page_of)
