# SPDX-License-Identifier: GPL-3.0-or-later
"""A button on messages that shows their raw data, as a text file on a message that only this PC has, and "Copy Raw
Data" in menus. Private fields (SENSITIVE) are left out, unless a setting says otherwise."""

import json

from oncord_api import (
    api,
    copy_text,
    define_settings,
    fetch_message,
    local_file,
    local_message,
    message_button,
    message_menu,
    role_menu,
    send_event,
    server_menu,
    user_menu,
)

NAME = "ViewRaw"
DESCRIPTION = "Shows the raw data of messages, and copies that of people, servers and roles"
LABEL = "Copy Raw Data"
CATEGORY = "Developer"
HOW = None
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "sortKeys": {
            "type": "bool",
            "label": "Sort by name",
            "description": "Puts the fields in alphabetical order",
            "default": True,
        },
        "stripSensitiveData": {
            "type": "bool",
            "label": "Leave out private data",
            "description": "Leaves out things like your email address and phone number",
            "default": True,
        },
    },
)

SENSITIVE = (
    "email",
    "phone",
    "personal_connection_id",
    "fingerprint",
    "token",
    "mfa_enabled",
    "verified",
    "purchased_flags",
    "premium_usage_flags",
    "nsfw_allowed",
    "authenticator_types",
)


NEVER = ("token", "fingerprint")  # whoever has them has your account


def strip(node, fields):
    if isinstance(node, dict):
        return {k: strip(v, fields) for k, v in node.items() if k not in fields}
    if isinstance(node, list):
        return [strip(v, fields) for v in node]
    return node


def get(path):
    status, data = api("GET", path)
    if status != 200:
        return None, "Discord said {}.".format(status or "nothing")
    return data, None


def pretty(data):
    store = SETTINGS.store
    data = strip(data, SENSITIVE if store.stripSensitiveData else NEVER)
    return json.dumps(data, indent=4, sort_keys=store.sortKeys, ensure_ascii=False)


def view(cid, mid):
    data, problem = fetch_message(cid, mid)
    if problem:
        return problem
    msg = local_message(cid, "The raw data of a message. Only you see this.")
    if data.get("content"):
        local_file(msg, "content.txt", str(data["content"]))
    local_file(msg, f"message-{mid}.json", pretty(data))
    send_event("MESSAGE_CREATE", msg)
    return None


def copied(data, problem):
    if problem:
        return problem
    return "Copied the raw data." if copy_text(pretty(data)) else "Couldn't reach the clipboard."


def copy_role(gid, role_id):
    if not gid:
        return "oncord hasn't seen which server that role is in."
    data, problem = get(f"/guilds/{gid}/roles")
    role = next((r for r in data or [] if isinstance(r, dict) and r.get("id") == role_id), None)
    return copied(role, problem or (None if role else "No such role."))


message_button(NAME, "view", "View Raw", view, icon="AngleBrackets")
message_menu(NAME, "copy", "Copy Raw Data", lambda cid, mid: copied(*fetch_message(cid, mid)), icon="Copy")
user_menu(NAME, "copy", "Copy Raw Data", lambda uid, gid: copied(*get(f"/users/{uid}/profile")))
server_menu(NAME, "copy", "Copy Raw Data", lambda gid: copied(*get(f"/guilds/{gid}")))
role_menu(NAME, "copy", "Copy Raw Data", copy_role)
