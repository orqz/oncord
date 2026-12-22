# SPDX-License-Identifier: GPL-3.0-or-later

from datetime import datetime

from oncord_api import ServerNames, api, created_ms, known_user, server_menu, who

NAME = "ServerInfo"
DESCRIPTION = "Shows the owner, age, members and boosts of a server"
CATEGORY = "Servers & Members"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False

VERIFICATION = ["none", "email needed", "email + account 5 min old", "email + 10 min in the server", "phone needed"]
NSFW = ["Default", "Explicit", "Safe", "Age-Restricted"]
FILTER = ["Disabled", "Members without roles", "All members"]
MFA = ["Off", "On"]
names = ServerNames()
EVENTS = names.EVENTS


def on_dispatch(event, data):
    return names.on_dispatch(event, data)


def pick(table, i):
    return table[i] if isinstance(i, int) and 0 <= i < len(table) else str(i)


def on_command(args):
    if not args.strip():
        return None
    found = names.find(args)
    if len(found) != 1:
        return names.not_one(found)
    gid = found[0]
    status, g = api("GET", f"/guilds/{gid}?with_counts=true")
    if status != 200 or not isinstance(g, dict):
        return f"Couldn't read the server ({status})."
    made = created_ms(gid) // 1000
    lines = ["**{}**".format(g.get("name") or names.get(gid, gid))]
    if g.get("description"):
        lines.append(g["description"])
    if g.get("icon"):
        ext = "gif" if str(g["icon"]).startswith("a_") else "png"
        lines.append("https://cdn.discordapp.com/icons/{}/{}.{}?size=512".format(gid, g["icon"], ext))
    rows = [
        ("Owner", "<@{}>".format(g["owner_id"]) if g.get("owner_id") else "?"),
        ("Created", f"<t:{made}:F> (<t:{made}:R>)"),
        (
            "Members",
            "{} ({} online)".format(g.get("approximate_member_count", "?"), g.get("approximate_presence_count", "?")),
        ),
        ("Server boosts", "{} (level {})".format(g.get("premium_subscription_count") or 0, g.get("premium_tier") or 0)),
        ("Roles", len(g.get("roles") or [])),
        ("Emojis", len(g.get("emojis") or [])),
        ("Stickers", len(g.get("stickers") or [])),
        ("Verification level", pick(VERIFICATION, g.get("verification_level"))),
        ("Explicit content filter", pick(FILTER, g.get("explicit_content_filter"))),
        ("NSFW level", pick(NSFW, g.get("nsfw_level"))),
        ("2FA for moderators", pick(MFA, g.get("mfa_level"))),
        ("Vanity link", "discord.gg/" + g["vanity_url_code"] if g.get("vanity_url_code") else "none"),
        ("Server id", gid),
    ]
    lines += [f"**{k}:** {v}" for k, v in rows]
    if g.get("features"):
        lines.append("**Features:** " + ", ".join(sorted(str(f).replace("_", " ").title() for f in g["features"])))
    return "\n".join(lines)


def menu_info(gid):
    status, g = api("GET", f"/guilds/{gid}?with_counts=true")
    if status != 200 or not isinstance(g, dict):
        return "Couldn't read the server ({}).".format(status or "no answer")
    owner = known_user(g["owner_id"]) if g.get("owner_id") else None
    made = datetime.fromtimestamp(created_ms(gid) / 1000)
    return " · ".join(
        [g.get("name") or names.get(gid, gid)]
        + (["owned by " + who(owner)] if owner else [])
        + [
            "made {} {}".format(made.day, made.strftime("%b %Y")),
            "{:,} members, {:,} online".format(
                g.get("approximate_member_count") or 0, g.get("approximate_presence_count") or 0
            ),
            "{} boosts (level {})".format(g.get("premium_subscription_count") or 0, g.get("premium_tier") or 0),
            "{} roles".format(len(g.get("roles") or [])),
        ]
    )


server_menu(NAME, "info", "Server Info", menu_info)
