"""IgnoreActivities, ported from Vencord's ignoreActivities (src/plugins/ignoreActivities).

Vencord filters your own activities before Discord sees them; here the proxy
does the same to the presence Phoenix sends (op 3, and the first one inside
identify, op 2). The decision is Vencord's isActivityNotIgnored, in its order:
  1. the activity's application id is in the Filter List (idsList, plain text
     search like Vencord): hidden in Blacklist mode, kept in Whitelist mode;
  2. otherwise its type: ignorePlaying / Streaming / Listening / Watching /
     Competing (types 0, 1, 2, 3, 5);
  3. otherwise the ignored activities list: hidden if its application id is
     on it (unless Whitelist mode and the id is in the Filter List). Vencord
     fills that list from the Registered Games menu and the activities
     launcher; here you fill it in the oncord DM, by application id or by name
     (case doesn't matter):
    ignoreactivities add Minecraft
    ignoreactivities add 356875570916753438
    ignoreactivities list
    ignoreactivities remove 1
    ignoreactivities importcustomrpc   (Vencord's "Import CustomRPC ID")
Custom statuses (type 4) are never touched. Changing a setting re-sends your
presence, like Vencord's recalculateActivities."""
from oncord_api import config, define_settings, presence_of, resend_presence, save_config

NAME = "IgnoreActivities"
DESCRIPTION = ("Ignore activities from showing up on your status ONLY. You can configure which ones are "
               "specifically ignored from the Registered Games and Activities tabs, or use the general "
               "settings below")
ENABLED_BY_DEFAULT = False

WHITELIST, BLACKLIST = 0, 1
GAME, EMBEDDED = 0, 1


def _changed(_value=None):
    resend_presence()


def _ids_changed(value):
    ids = list(dict.fromkeys(i.strip() for i in str(value).split(",") if i.strip()))
    cfg = config(NAME)
    cfg["idsList"] = ", ".join(ids)
    save_config(NAME, cfg)
    resend_presence()


SETTINGS = define_settings(NAME, {
    "listMode": {"type": "select", "label": "List mode", "description": "Change the mode of the filter list",
                 "default": WHITELIST, "options": [(WHITELIST, "Whitelist"), (BLACKLIST, "Blacklist")],
                 "on_change": _changed},
    "idsList": {"type": "string", "label": "Filter list",
                "description": "Comma separated list of activity IDs to filter (Useful for filtering specific "
                               "RPC activities and CustomRPC",
                "default": "", "on_change": _ids_changed},
    "ignorePlaying": {"type": "bool", "label": "Ignore playing",
                      "description": "Ignore all playing activities (These are usually game and RPC activities)",
                      "default": False, "on_change": _changed},
    "ignoreStreaming": {"type": "bool", "label": "Ignore streaming",
                        "description": "Ignore all streaming activities", "default": False, "on_change": _changed},
    "ignoreListening": {"type": "bool", "label": "Ignore listening",
                        "description": "Ignore all listening activities (These are usually Spotify activities)",
                        "default": False, "on_change": _changed},
    "ignoreWatching": {"type": "bool", "label": "Ignore watching",
                       "description": "Ignore all watching activities", "default": False, "on_change": _changed},
    "ignoreCompeting": {"type": "bool", "label": "Ignore competing",
                        "description": "Ignore all competing activities (These are normally special game activities)",
                        "default": False, "on_change": _changed},
})
TYPE_SETTING = {0: "ignorePlaying", 1: "ignoreStreaming", 2: "ignoreListening", 3: "ignoreWatching",
                5: "ignoreCompeting"}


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


def type_ignored(kind, app_id):
    if app_id and app_id in SETTINGS.store.idsList:
        return SETTINGS.store.listMode == BLACKLIST
    key = TYPE_SETTING.get(kind)
    return bool(key and SETTINGS.get(key))


def shown(a):
    if not isinstance(a, dict) or a.get("type") == 4:
        return True
    app_id = a.get("application_id")
    app_id = str(app_id) if app_id is not None else None
    if type_ignored(a.get("type"), app_id):
        return False
    entries = ignored()
    if app_id is not None:
        if SETTINGS.store.listMode == WHITELIST and app_id in SETTINGS.store.idsList:
            return True
        if any(e.get("id") == app_id for e in entries):
            return False
    name = str(a.get("name", "")).casefold()
    return not any(e.get("id") is None and e["name"].casefold() == name for e in entries)


def on_send(op, d):
    p = presence_of(op, d)
    acts = p.get("activities") if p else None
    if not isinstance(acts, list):
        return False
    kept = [a for a in acts if shown(a)]
    if len(kept) == len(acts):
        return False
    p["activities"] = kept
    return True


def push_id(app_id):
    ids = [i.strip() for i in SETTINGS.store.idsList.split(",") if i.strip()]
    if app_id in ids:
        return True
    SETTINGS.set("idsList", ", ".join(ids + [app_id]))
    return False


def custom_rpc_id():
    return str(config("CustomRPC").get("appID") or "").strip()


def on_command(args):
    words = args.split(maxsplit=1)
    cmd = words[0].lower() if words else ""
    current = ignored()
    if cmd == "list":
        if not current:
            return "Nothing ignored yet. Add a game: `ignoreactivities add Minecraft`"
        return "\n".join("{}. {}".format(i + 1, e["name"] if e.get("id") in (None, e["name"])
                                         else "{} ({})".format(e["name"], e["id"]))
                         for i, e in enumerate(current))
    if cmd == "add" and len(words) == 2:
        what = words[1].strip()
        by_id = what.isdigit()
        if any((e.get("id") == what) if by_id else (e.get("id") is None and e["name"].casefold() == what.casefold())
               for e in current):
            return "`{}` is already ignored.".format(what)
        save_ignored(current + [{"id": what if by_id else None, "name": what, "type": GAME}])
        return "Ignoring `{}`.".format(what)
    if cmd == "remove" and len(words) == 2 and words[1].strip().isdigit():
        i = int(words[1]) - 1
        if not 0 <= i < len(current):
            return "There's no entry {}.".format(i + 1)
        gone = current.pop(i)
        save_ignored(current)
        return "No longer ignoring `{}`.".format(gone["name"])
    if cmd in ("add", "remove"):
        return "Use `ignoreactivities add Minecraft` or `ignoreactivities remove 1`."
    if cmd == "importcustomrpc":
        app_id = custom_rpc_id()
        if not app_id:
            return "CustomRPC application ID is not set."
        if push_id(app_id):
            return "CustomRPC application ID is already added."
        return "Imported CustomRPC application ID `{}` to the filter list.".format(app_id)
    return None
