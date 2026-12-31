# SPDX-License-Identifier: GPL-3.0-or-later
# Based on SlashCommandPriority, a private Vencord plugin by 492707412504215552,
# licensed under GPL-3.0-or-later. Ported to oncord by 1498977251134279900, December 2026.

import re

from oncord_api import config, default_avatar, define_settings, save_keys

NAME = "SlashCommandPriority"
DESCRIPTION = "Puts the bots you pick first in the slash command suggestions"
SETUP = "open the slash command menu once, then pick bots in its settings"
CATEGORY = "Chat"
AUTHOR = "492707412504215552 (original) and 1498977251134279900 (oncord port)"
RESTART_NEEDED = True

INDEX = re.compile(r"^/(?:users/@me|channels/\d+|guilds/\d+|applications/\d+)/application-command-index$")


def _entry(item):
    if isinstance(item, dict):
        value = item.get("id")
        app_id = str(value).strip() if value is not None else ""
        name = str(item.get("name") or f"App {app_id}")
        icon = item.get("icon") or None
    elif isinstance(item, str):
        app_id = item.strip()
        name = f"App {app_id}"
        icon = None
    else:
        return None
    if not app_id:
        return None
    return {"id": app_id, "name": name, "icon": icon}


def _entries(key):
    raw = config(NAME).get(key)
    if isinstance(raw, str):
        raw = [part for part in re.split(r"[\s,]+", raw) if part]
    if not isinstance(raw, list):
        return []

    entries = []
    for item in raw:
        entry = _entry(item)
        if entry:
            entries.append(entry)
    return entries


def _icon_url(entry):
    if entry.get("icon"):
        return f"https://cdn.discordapp.com/app-icons/{entry['id']}/{entry['icon']}.webp?size=64"
    return default_avatar(entry["id"])


def _remember_authorized(apps):
    if not isinstance(apps, list):
        return
    current = _entries("authorizedApps")
    by_id = {entry["id"]: entry for entry in current}
    order = [entry["id"] for entry in current]
    for item in apps:
        entry = _entry(item)
        if not entry:
            continue
        known = by_id.get(entry["id"])
        if known and entry["name"] == f"App {entry['id']}":
            entry["name"] = known["name"]
            entry["icon"] = entry["icon"] or known["icon"]
        if entry["id"] not in by_id:
            order.append(entry["id"])
        by_id[entry["id"]] = entry
    updated = [by_id[app_id] for app_id in order]
    if updated != current:
        save_keys(NAME, {"authorizedApps": updated})


def _label(text):
    return str(text).replace("|", "\uff5c").replace("=", "\uff1d")


def _options(key):
    known = {entry["id"]: entry for entry in _entries("authorizedApps")}
    for entry in _entries(key):
        known.setdefault(entry["id"], entry)
    entries = sorted(known.values(), key=lambda entry: (entry["name"].casefold(), entry["id"]))
    return [(entry["id"], _label(entry["name"]), _icon_url(entry)) for entry in entries]


def _text(key):
    return ", ".join(entry["id"] for entry in _entries(key))


def _write_ids(key, text):
    previous = {entry["id"]: entry for entry in _entries(key)}
    known = {entry["id"]: entry for entry in _entries("authorizedApps")}
    entries = []
    seen = set()
    for app_id in re.split(r"[\s,]+", text):
        if not app_id or app_id in seen:
            continue
        seen.add(app_id)
        entries.append(
            previous.get(app_id) or known.get(app_id) or {"id": app_id, "name": f"App {app_id}", "icon": None}
        )
    save_keys(NAME, {key: entries})


SETTINGS = define_settings(
    NAME,
    {
        "sortResults": {
            "type": "bool",
            "label": "Sort commands",
            "description": "Reorders each app's commands too, not only the app sections",
            "default": True,
        },
        "priorityApps": {
            "type": "picker",
            "label": "Priority bots",
            "description": "Bots ranked first in slash command suggestions after restarting Discord",
            "default": [],
            "options": lambda: _options("priorityApps"),
            "get": lambda: _text("priorityApps"),
            "set": lambda text: _write_ids("priorityApps", text),
        },
        "hiddenApps": {
            "type": "picker",
            "label": "Hidden bots",
            "description": "Bots left out of slash command suggestions after restarting Discord",
            "default": [],
            "options": lambda: _options("hiddenApps"),
            "get": lambda: _text("hiddenApps"),
            "set": lambda text: _write_ids("hiddenApps", text),
        },
    },
)


def _id_of(item):
    value = item.get("id") if isinstance(item, dict) else None
    return str(value) if value is not None else ""


def _app_id_of(command):
    value = command.get("application_id") if isinstance(command, dict) else None
    return str(value) if value is not None else ""


def _arrange(items, id_of, priority, ranks, hidden, sort):
    visible = [item for item in items if id_of(item) not in hidden] if hidden else items
    if not sort or not priority:
        return visible
    return sorted(visible, key=lambda item: ranks.get(id_of(item), len(priority)))


def _reorder(data):
    applications = data.get("applications")
    commands = data.get("application_commands")
    applications = applications if isinstance(applications, list) else None
    commands = commands if isinstance(commands, list) else None
    if applications is None and commands is None:
        return False

    priority = [entry["id"] for entry in _entries("priorityApps")]
    hidden = {entry["id"] for entry in _entries("hiddenApps")}
    ranks = {}
    for index, app_id in enumerate(priority):
        ranks.setdefault(app_id, index)
    sort_commands = bool(SETTINGS.store.sortResults)

    changed = False
    if applications is not None:
        arranged = _arrange(applications, _id_of, priority, ranks, hidden, True)
        if arranged != applications:
            data["applications"] = arranged
            changed = True
    if commands is not None:
        arranged = _arrange(commands, _app_id_of, priority, ranks, hidden, sort_commands)
        if arranged != commands:
            data["application_commands"] = arranged
            changed = True
    return changed


def on_response(req, data):
    if req.method != "GET" or not INDEX.match(req.oncord_path) or not isinstance(data, dict):
        return False
    _remember_authorized(data.get("applications"))
    return _reorder(data)
