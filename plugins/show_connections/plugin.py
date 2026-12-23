# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows a person's connected accounts (Steam, Spotify, GitHub, ...) in the small profile, and names them from
their menu. The profile's come with the answer Phoenix asks for when it
opens; the pictures are Phoenix's own."""

from urllib.parse import quote

import profile_lines
from oncord_api import api, copy_text, known_user, notify, open_link, user_menu, who

NAME = "ShowConnections"
DESCRIPTION = "Shows the accounts someone linked to their profile"
CATEGORY = "Profiles"
HOW = None
RESTART_NEEDED = False
NATIVE = True
PARTLY_NATIVE = True

SHOW = 8  # what fits in a notice
FIRST = 9  # shown in the profile before "+3 more"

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


# the types whose picture in Phoenix isn't named after the type
PICTURES = {
    "bungie": "platforms/img_bungie_light.svg",
    "domain": "platforms/img_domain_light.svg",
    "epicgames": "platforms/img_account_sync_epic_light.svg",
    "leagueoflegends": "platforms/img_account_sync_league_of_legends_light_and_dark.svg",
    "playstation-stg": "platforms/img_account_sync_playstation_light.svg",
    "riotgames": "platforms/img_account_sync_riot_light_and_dark.svg",
    "roblox": "platforms/img_roblox_light.svg",
    "twitter": "platforms/img_account_sync_x_light.svg",
    "twitter_legacy": "platforms/img_account_sync_twitter_light_and_dark.svg",
}
ONE_LOOK = ("battlenet", "bluesky", "crunchyroll", "ebay", "facebook", "instagram", "mastodon", "paypal", "reddit")
ONE_LOOK += ("samsung", "skype", "spotify", "twitch", "youtube")  # "..._light_and_dark.svg"
LIGHT_LOOK = ("github", "letterboxd", "playstation", "steam", "tiktok", "xbox")  # "..._light.svg"

# type -> the address of someone's page there
PAGES = {
    "bluesky": "https://bsky.app/profile/{name}",
    "domain": "https://{name}",
    "ebay": "https://www.ebay.com/usr/{name}",
    "github": "https://github.com/{name}",
    "instagram": "https://www.instagram.com/{name}",
    "paypal": "https://www.paypal.me/{name}",
    "reddit": "https://www.reddit.com/user/{name}",
    "roblox": "https://www.roblox.com/users/{id}/profile",
    "spotify": "https://open.spotify.com/user/{id}",
    "steam": "https://steamcommunity.com/profiles/{id}",
    "tiktok": "https://www.tiktok.com/@{name}",
    "twitch": "https://www.twitch.tv/{name}",
    "twitter": "https://x.com/{name}",
    "youtube": "https://www.youtube.com/channel/{id}",
}

sections = profile_lines.Sections("connections")


def picture(kind):
    if kind in ONE_LOOK:
        return f"platforms/img_account_sync_{kind}_light_and_dark.svg"
    if kind in LIGHT_LOOK:
        return f"platforms/img_account_sync_{kind}_light.svg"
    return PICTURES.get(kind, "")


def button(account):
    """A click opens the account's page, or copies its name where there is none."""
    kind = account.get("type") or ""
    name = str(account.get("name") or account.get("id"))
    page = PAGES.get(kind)
    if page:
        command = "open " + page.format(name=quote(name, safe=""), id=quote(str(account.get("id") or ""), safe=""))
    else:
        command = "copy " + name
    return profile_lines.item(name if picture(kind) else f"{platform(kind or '?')}: {name}", picture(kind), command)


def on_response(req, data):
    opened = profile_lines.opened(req, data)
    if opened:
        found = [a for a in data.get("connected_accounts") or [] if a.get("name") or a.get("id")]
        sections.set(opened[0], None, profile_lines.BUTTONS, "Connections", [button(a) for a in found], first=FIRST)
    return False


def on_command(args):
    """A click on an account in a profile."""
    what, _, value = args.partition(" ")
    if what == "open":
        open_link(value)
    elif what == "copy":
        notify(f"Copied: {value}" if copy_text(value) else value)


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
