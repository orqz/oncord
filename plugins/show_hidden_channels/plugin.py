# SPDX-License-Identifier: GPL-3.0-or-later
"""Lists a server's channels you can't open.

Discord sends most of them "obfuscated": only the id, kind, category and place are real. native.c adds them to the
channel list and stops them from opening; a click arrives here as "about <channel id>". core/hidden_channels.py answers
every request Phoenix makes about them, so none reaches Discord.
"""

import hidden_channels
import oncord_guilds
from oncord_api import notify, server_menu

NAME = "ShowHiddenChannels"
DESCRIPTION = "Lists the channels you can't open, and who can if Discord says so"
CATEGORY = "Servers & Members"
HOW = None  # it also shows by itself
ENABLED_BY_DEFAULT = False
NATIVE = True
SYSTEMS = ("linux", "windows")  # native.addr.h has no macOS addresses yet
RESTART_NEEDED = True  # Phoenix keeps a server's list until something in it changes

VIEW_CHANNEL, ADMINISTRATOR = 1 << 10, 1 << 3
CATEGORY_TYPE = 4
KINDS = {
    0: "text channel",
    2: "voice channel",
    CATEGORY_TYPE: "category",
    5: "announcement channel",
    13: "stage",
    15: "forum",
    16: "media channel",
}


def kind(c, many=False):
    word = KINDS.get(c["type"], "channel")
    if not many:
        return word
    return "categories" if word == "category" else word + "s"


def roles_that_see(c, roles):
    """The names of the roles that can see a channel that came with its permissions, highest first."""
    everyone = roles.get(c["guild"]) or {}
    names = []
    for r in sorted(roles.values(), key=lambda r: -(r.get("position") or 0)):
        perms = int(everyone.get("permissions") or 0) | int(r.get("permissions") or 0)
        for_all = c["guild"] in c["allowed"] or (perms & VIEW_CHANNEL and c["guild"] not in c["denied"])
        if perms & ADMINISTRATOR or r["id"] in c["allowed"] or (for_all and r["id"] not in c["denied"]):
            names.append(r.get("name") or r["id"])
    return names


def describe(c):
    """What Discord says about a hidden channel, for a notice."""
    if c["obfuscated"]:
        return f"You can't open this {kind(c)}. Discord doesn't say its name or which roles can see it."
    text = f"You can't open {c['name'] or 'this ' + kind(c)}."
    roles = oncord_guilds.roles(c["guild"], ask=True)
    if not roles:
        return text + " Its roles couldn't be looked up."
    names = roles_that_see(c, roles)
    text += " Roles that can see it: " + (", ".join(names) if names else "none") + "."
    if c["people"]:
        text += f" Also {c['people']} " + ("person" if c["people"] == 1 else "people") + " by name."
    return text


def on_command(args):
    word, _, cid = args.partition(" ")
    c = hidden_channels.about(cid) if word == "about" else None
    if c:
        notify(describe(c))


def count(guild_id):
    """The server menu's "Hidden Channels"."""
    found = [c for c in hidden_channels.listed().values() if c["guild"] == str(guild_id)]
    name = oncord_guilds.guild_name(guild_id, ask=True) or "This server"
    if not found:
        return f"{name}: no hidden channels seen. Open the server first, so that its channel list is drawn."
    kinds = {}
    for c in found:
        kinds.setdefault(c["type"], []).append(c)
    parts = [f"{len(cs)} {kind(cs[0], len(cs) != 1)}" for _, cs in sorted(kinds.items(), key=lambda k: k[0] or 0)]
    return f"Hidden in {name}: " + ", ".join(parts)


server_menu(NAME, "hidden", "Hidden Channels", count)
