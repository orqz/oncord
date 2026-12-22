# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import api, known_user, user_id_in, user_menu, who

NAME = "ShowConnections"
DESCRIPTION = "Shows the accounts someone linked to their profile"
CATEGORY = "Profiles"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False


PLATFORMS = {
    "battlenet": ("Battle.net", None),
    "bluesky": ("Bluesky", lambda a: "https://bsky.app/profile/" + a["id"]),
    "bungie": ("Bungie.net", None),
    "crunchyroll": ("Crunchyroll", None),
    "domain": ("Domain", lambda a: "https://" + a["name"]),
    "ebay": ("eBay", lambda a: "https://www.ebay.com/usr/" + a["name"]),
    "epicgames": ("Epic Games", None),
    "facebook": ("Facebook", None),
    "github": ("GitHub", lambda a: "https://github.com/" + a["name"]),
    "instagram": ("Instagram", lambda a: "https://www.instagram.com/" + a["name"]),
    "leagueoflegends": ("League of Legends", None),
    "mastodon": ("Mastodon", lambda a: mastodon(a["name"])),
    "paypal": ("PayPal", None),
    "playstation": ("PlayStation Network", None),
    "playstation-stg": ("PlayStation Network", None),
    "reddit": ("Reddit", lambda a: "https://www.reddit.com/u/" + a["name"]),
    "riotgames": ("Riot Games", None),
    "roblox": ("Roblox", lambda a: "https://www.roblox.com/users/{}/profile".format(a["id"])),
    "skype": ("Skype", None),
    "spotify": ("Spotify", lambda a: "https://open.spotify.com/user/" + a["id"]),
    "steam": ("Steam", lambda a: "https://steamcommunity.com/profiles/" + a["id"]),
    "tiktok": ("TikTok", lambda a: "https://www.tiktok.com/@" + a["name"]),
    "twitch": ("Twitch", lambda a: "https://www.twitch.tv/" + a["name"]),
    "twitter": ("X", lambda a: "https://x.com/" + a["name"]),
    "twitter_legacy": ("Twitter", lambda a: "https://twitter.com/" + a["name"]),
    "xbox": ("Xbox", None),
    "youtube": ("YouTube", lambda a: "https://www.youtube.com/channel/" + a["id"]),
}


def mastodon(name):
    parts = name.lstrip("@").split("@")
    return f"https://{parts[1]}/@{parts[0]}" if len(parts) == 2 and parts[1] else None


def describe(a):
    kind = str(a.get("type") or "?")
    label, link = PLATFORMS.get(kind, (kind.replace("_", " ").title(), None))
    line = "- **{}**: {}".format(label, a.get("name") or a.get("id") or "?")
    if a.get("verified"):
        line += " ✅"
    url = None
    if link:
        try:
            url = link({"id": str(a.get("id") or ""), "name": str(a.get("name") or "")})
        except Exception:
            url = None
    if url:
        line += f" <{url}>"
    return line


def on_command(args):
    if not args.strip():
        return None
    uid = user_id_in(args.strip())
    if not uid:
        return "Use: showconnections <user id or @mention>"
    status, profile = api("GET", f"/users/{uid}/profile")
    if status != 200 or not isinstance(profile, dict):
        return f"Couldn't read <@{uid}>'s profile ({status})."
    accounts = [a for a in profile.get("connected_accounts") or [] if isinstance(a, dict)]
    if not accounts:
        return f"<@{uid}> has no connections showing."
    lines = [f"**Connections of <@{uid}> ({len(accounts)}):**"]
    return "\n".join(lines + [describe(a) for a in accounts])


SHOW = 8  # what fits in a notice


def menu_connections(uid, gid):
    status, profile = api("GET", f"/users/{uid}/profile")
    if status != 200 or not isinstance(profile, dict):
        return "Couldn't read that profile ({}).".format(status or "no answer")
    person = known_user(uid) or profile.get("user")
    name = who(person) if person else uid
    found = [
        "{} {}".format(
            PLATFORMS.get(a.get("type"), (str(a.get("type") or "?").replace("_", " ").title(), None))[0],
            a.get("name") or a.get("id") or "?",
        )
        for a in profile.get("connected_accounts") or []
        if isinstance(a, dict)
    ]
    if not found:
        return f"{name} shows no connections."
    more = f" and {len(found) - SHOW} more" if len(found) > SHOW else ""
    return "{}: {}{}".format(name, ", ".join(f[:40] for f in found[:SHOW]), more)


user_menu(NAME, "show", "Show Connections", menu_connections)
