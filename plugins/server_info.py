from oncord_api import api

NAME = "ServerInfo"
DESCRIPTION = "Allows you to view info about a server"
ENABLED_BY_DEFAULT = False

DISCORD_EPOCH = 1420070400
VERIFICATION = ["None", "Low", "Medium", "High", "Highest"]
NSFW = ["Default", "Explicit", "Safe", "Age-Restricted"]
FILTER = ["Disabled", "Members without roles", "All members"]
MFA = ["Off", "On"]
names = {}


def guild_name(g):
    return (g.get("properties") or {}).get("name") or g.get("name")


def on_dispatch(event, data):
    if event == "READY" and isinstance(data, dict):
        for g in data.get("guilds") or []:
            if isinstance(g, dict) and g.get("id"):
                names[g["id"]] = guild_name(g) or g["id"]
    elif event in ("GUILD_CREATE", "GUILD_UPDATE") and isinstance(data, dict) and data.get("id"):
        names[data["id"]] = guild_name(data) or names.get(data["id"]) or data["id"]
    elif event == "GUILD_DELETE" and isinstance(data, dict):
        names.pop(data.get("id"), None)
    return False


def find(text):
    text = text.strip()
    if text.isdigit():
        return [text]
    low = text.lower()
    exact = [g for g, n in names.items() if (n or "").lower() == low]
    return exact or [g for g, n in names.items() if low and low in (n or "").lower()]


def pick(table, i):
    return table[i] if isinstance(i, int) and 0 <= i < len(table) else str(i)


def on_command(args):
    if not args.strip():
        return None
    found = find(args)
    if len(found) != 1:
        return "No server called that." if not found else "Which one? " + ", ".join(names[g] for g in found[:10])
    gid = found[0]
    status, g = api("GET", "/guilds/{}?with_counts=true".format(gid))
    if status != 200 or not isinstance(g, dict):
        return "Couldn't read the server ({}).".format(status)
    made = (int(gid) >> 22) // 1000 + DISCORD_EPOCH
    lines = ["**{}**".format(g.get("name") or names.get(gid, gid))]
    if g.get("description"):
        lines.append(g["description"])
    if g.get("icon"):
        ext = "gif" if str(g["icon"]).startswith("a_") else "png"
        lines.append("https://cdn.discordapp.com/icons/{}/{}.{}?size=512".format(gid, g["icon"], ext))
    rows = [
        ("Owner", "<@{}>".format(g["owner_id"]) if g.get("owner_id") else "?"),
        ("Created", "<t:{0}:F> (<t:{0}:R>)".format(made)),
        ("Members", "{} ({} online)".format(g.get("approximate_member_count", "?"), g.get("approximate_presence_count", "?"))),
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
    lines += ["**{}:** {}".format(k, v) for k, v in rows]
    if g.get("features"):
        lines.append("**Features:** " + ", ".join(sorted(str(f).replace("_", " ").title() for f in g["features"])))
    return "\n".join(lines)
