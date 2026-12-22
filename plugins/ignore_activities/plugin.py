# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import config, define_settings, id_list, presence_of, resend_presence, save_config

NAME = "IgnoreActivities"
DESCRIPTION = "Keeps the games and activities you choose off your profile"
SETUP = "choose what to hide in its settings"
CATEGORY = "Privacy"
ENABLED_BY_DEFAULT = False

WHITELIST, BLACKLIST = 0, 1
GAME = 0
CUSTOM_STATUS = 4  # an activity's type


def _changed(_value=None):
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
    cfg = config(NAME)
    out = [e for e in cfg.get("ignoredActivities", []) if isinstance(e, dict) and e.get("name")]
    out += [{"id": None, "name": n, "type": GAME} for n in cfg.get("names", []) if isinstance(n, str)]
    return out


def save_ignored(entries):
    cfg = config(NAME)
    cfg.pop("names", None)
    cfg["ignoredActivities"] = entries
    save_config(NAME, cfg)
    resend_presence()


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


def custom_rpc_id():
    return str(config("CustomRPC").get("appID") or "").strip()


def on_command(args):
    words = args.split(maxsplit=1)
    cmd = words[0].lower() if words else ""
    current = ignored()
    if cmd == "list":
        if not current:
            return "Nothing ignored yet. Add a game: `ignoreactivities add Minecraft`"
        return "\n".join(
            "{}. {}".format(
                i + 1, e["name"] if e.get("id") in (None, e["name"]) else "{} ({})".format(e["name"], e["id"])
            )
            for i, e in enumerate(current)
        )
    if cmd == "add" and len(words) == 2:
        what = words[1].strip()
        by_id = what.isdigit()
        if any(
            (e.get("id") == what) if by_id else (e.get("id") is None and e["name"].casefold() == what.casefold())
            for e in current
        ):
            return f"`{what}` is already ignored."
        save_ignored(current + [{"id": what if by_id else None, "name": what, "type": GAME}])
        return f"Ignoring `{what}`."
    if cmd == "remove" and len(words) == 2 and words[1].strip().isdigit():
        i = int(words[1]) - 1
        if not 0 <= i < len(current):
            return f"There's no entry {i + 1}."
        gone = current.pop(i)
        save_ignored(current)
        return "No longer ignoring `{}`.".format(gone["name"])
    if cmd in ("add", "remove"):
        return "Use `ignoreactivities add Minecraft` or `ignoreactivities remove 1`."
    if cmd == "importcustomrpc":
        app_id = custom_rpc_id()
        if not app_id:
            return "CustomRPC has no application ID to add."
        listed = SETTINGS.store.idsList
        if app_id in id_list(listed):
            return "CustomRPC's application ID is on the activity list already."
        SETTINGS.set("idsList", f"{listed.rstrip(', ')}, {app_id}".lstrip(", "))
        return f"Added CustomRPC's application ID `{app_id}` to the activity list."
    return None
