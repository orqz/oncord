# SPDX-License-Identifier: GPL-3.0-or-later
"""Names a person's connected accounts (Steam, Spotify, GitHub, ...) in a notice."""

from oncord_api import api, known_user, user_menu, who

NAME = "ShowConnections"
DESCRIPTION = "Shows the accounts someone linked to their profile"
CATEGORY = "Profiles"
HOW = "Right-click a person, then oncord"
RESTART_NEEDED = False

SHOW = 8  # what fits in a notice

# the types whose name can't be made from the type itself
PLATFORMS = {
    "battlenet": "Battle.net",
    "bungie": "Bungie.net",
    "ebay": "eBay",
    "epicgames": "Epic Games",
    "github": "GitHub",
    "leagueoflegends": "League of Legends",
    "paypal": "PayPal",
    "playstation": "PlayStation Network",
    "playstation-stg": "PlayStation Network",
    "riotgames": "Riot Games",
    "tiktok": "TikTok",
    "twitter": "X",
    "twitter_legacy": "Twitter",
    "youtube": "YouTube",
}


def platform(kind):
    return PLATFORMS.get(kind) or kind.replace("_", " ").title()


def menu_connections(uid, _gid):
    status, profile = api("GET", f"/users/{uid}/profile")
    if status != 200 or not isinstance(profile, dict):
        return "Couldn't read that profile ({}).".format(status or "no answer")
    person = known_user(uid) or profile.get("user")
    name = who(person) if person else uid
    found = [
        "{} {}".format(platform(a.get("type") or "?"), a.get("name") or a.get("id") or "?")
        for a in profile.get("connected_accounts") or []
        if isinstance(a, dict)
    ]
    if not found:
        return f"{name} shows no connections."
    more = f" and {len(found) - SHOW} more" if len(found) > SHOW else ""
    return "{}: {}{}".format(name, ", ".join(f[:40] for f in found[:SHOW]), more)


user_menu(NAME, "show", "Show Connections", menu_connections)
