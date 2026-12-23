# SPDX-License-Identifier: GPL-3.0-or-later
"""Keeps chosen activities out of the presence Phoenix sends.

An id in the list always shows in Whitelist mode. Anything else is hidden if its type is switched off, its id is listed
in Blacklist mode, or its name is in "Games to hide". Custom statuses always stay.
"""

from oncord_api import config, define_settings, id_list, presence_of, resend_presence

NAME = "IgnoreActivities"
DESCRIPTION = "Keeps the games and activities you choose off your profile"
SETUP = "choose what to hide in its settings"
CATEGORY = "Privacy"

WHITELIST, BLACKLIST = 0, 1
CUSTOM_STATUS = 4  # an activity's type


def _changed(_value):
    resend_presence()


SETTINGS = define_settings(
    NAME,
    {
        "listMode": {
            "type": "select",
            "label": "List mode",
            "description": "Whether the listed activities always show or never do",
            "default": WHITELIST,
            "options": [(WHITELIST, "Whitelist"), (BLACKLIST, "Blacklist")],
            "on_change": _changed,
        },
        "idsList": {
            "type": "string",
            "label": "Activity list",
            "description": "Application IDs, separated by commas",
            "default": "",
            "on_change": _changed,
        },
        "namesList": {
            "type": "string",
            "label": "Games to hide",
            "description": "Names of games and activities, separated by commas",
            "default": "",
            "on_change": _changed,
        },
        "ignorePlaying": {
            "type": "bool",
            "label": "Hide Playing",
            "description": "Hides games and most other activities",
            "default": False,
            "on_change": _changed,
        },
        "ignoreStreaming": {
            "type": "bool",
            "label": "Hide Streaming",
            "description": "Hides that you're streaming",
            "default": False,
            "on_change": _changed,
        },
        "ignoreListening": {
            "type": "bool",
            "label": "Hide Listening",
            "description": "Hides Spotify and other music",
            "default": False,
            "on_change": _changed,
        },
        "ignoreWatching": {
            "type": "bool",
            "label": "Hide Watching",
            "description": "Hides what you're watching",
            "default": False,
            "on_change": _changed,
        },
        "ignoreCompeting": {
            "type": "bool",
            "label": "Hide Competing",
            "description": "Hides competitions, which few games report",
            "default": False,
            "on_change": _changed,
        },
    },
)
SWITCHES = {  # activity type -> the setting that hides it
    0: "ignorePlaying",
    1: "ignoreStreaming",
    2: "ignoreListening",
    3: "ignoreWatching",
    5: "ignoreCompeting",
}


def ignored():
    """What older versions saved: [{"id", "name"}], id None for one added by name. The oldest kept only
    names."""
    cfg = config(NAME)
    entries = [e for e in cfg.get("ignoredActivities", []) if isinstance(e, dict) and e.get("name")]
    return entries + [{"id": None, "name": n} for n in cfg.get("names", []) if isinstance(n, str)]


class Filter:
    """Everything that decides what stays, read once for a whole presence."""

    def __init__(self):
        listed = id_list(SETTINGS.store.idsList)
        entries = ignored()
        self.always = listed if SETTINGS.store.listMode == WHITELIST else set()
        self.types = {kind for kind, key in SWITCHES.items() if SETTINGS.get(key)}
        self.ids = (listed - self.always) | {str(e["id"]) for e in entries if e.get("id")}
        by_name = SETTINGS.store.namesList.split(",") + [e["name"] for e in entries if not e.get("id")]
        self.names = {n.strip().casefold() for n in by_name} - {""}

    def keeps(self, activity):
        if not isinstance(activity, dict) or activity.get("type") == CUSTOM_STATUS:
            return True
        app_id = str(activity.get("application_id") or "")
        if app_id in self.always:
            return True
        name = str(activity.get("name") or "").strip().casefold()
        return not (activity.get("type") in self.types or app_id in self.ids or name in self.names)


def on_send(op, d):
    p = presence_of(op, d)
    acts = p.get("activities") if p else None
    if not isinstance(acts, list):
        return False
    kept = list(filter(Filter().keeps, acts))
    if len(kept) == len(acts):
        return False
    p["activities"] = kept
    return True
