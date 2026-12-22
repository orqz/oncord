# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import PLAYING, api, config, define_settings, presence_of, resend_presence, save_config

NAME = "GameActivityToggle"
DESCRIPTION = "Switches your game activity on and off in one step"
SETUP = "switch off Game activity in its settings"
CATEGORY = "Privacy"
ENABLED_BY_DEFAULT = False

SETTINGS = define_settings(
    NAME,
    {
        "oldIcon": {
            "type": "bool",
            "label": "Old icon",
            "description": "Draw the controller icon the way Discord used to",
            "default": False,
            "hidden": True,
        },
        "location": {
            "type": "select",
            "label": "Location",
            "description": "Where the switch goes",
            "default": "PANEL",
            "options": [("PANEL", "Beside the mic and headphone buttons"), ("TOOLBOX", "Vencord Toolbox")],
            "hidden": True,
        },
        "showCurrentGame": {
            "type": "bool",
            "label": "Game activity",
            "description": "Shows the game you're playing on your profile",
            "default": True,
            "on_change": lambda _v: resend_presence(),
        },
    },
)

STATE = "showCurrentGame"


def show_current_game():
    return config(NAME).get(STATE, True) is not False


def set_show_current_game(on):
    cfg = config(NAME)
    cfg[STATE] = bool(on)
    save_config(NAME, cfg)
    resend_presence()


def on_send(op, d):
    if show_current_game():
        return False
    p = presence_of(op, d)
    acts = p.get("activities") if p else None
    if not isinstance(acts, list):
        return False
    kept = [a for a in acts if not (isinstance(a, dict) and a.get("type") == PLAYING)]
    if len(kept) == len(acts):
        return False
    p["activities"] = kept
    return True


def state_text():
    return "Game activity is **{}**.".format("on" if show_current_game() else "off")


ON = ("on", "enable", "enabled", "true", "yes", "show")
OFF = ("off", "disable", "disabled", "false", "no", "hide")


def spotify_command(arg):
    status, conns = api("GET", "/users/@me/connections")
    if status != 200 or not isinstance(conns, list):
        return f"Couldn't get your connections ({status})."
    spotify = [c for c in conns if isinstance(c, dict) and c.get("type") == "spotify" and not c.get("revoked")]
    if len(spotify) != 1:
        return f"Share Spotify Activity needs exactly one connected Spotify account (you have {len(spotify)})."
    acc = spotify[0]
    want = True if arg in ON else False if arg in OFF else not acc.get("show_activity", False)
    status, _ = api("PATCH", "/users/@me/connections/spotify/{}".format(acc.get("id")), {"show_activity": want})
    if not 200 <= status < 300:
        return f"Couldn't change it ({status})."
    return "Share Spotify Activity is now **{}**.".format("on" if want else "off")


def on_command(args):
    words = args.lower().split()
    if not words:
        return None
    if words == ["toggle"]:
        set_show_current_game(not show_current_game())
        return state_text()
    if words[0] == "game" and len(words) == 2 and words[1] in ON + OFF:
        set_show_current_game(words[1] in ON)
        return state_text()
    if words == ["status"]:
        return state_text()
    if words[0] == "spotify" and len(words) <= 2:
        return spotify_command(words[1] if len(words) == 2 else "")
    return None
