# SPDX-License-Identifier: GPL-3.0-or-later
"""Adds "Copy Raw Data" to the menus of messages, people, servers and roles.
Private fields (SENSITIVE) are left out."""

import json

from oncord_api import api, copy_text, fetch_message, message_menu, role_menu, server_menu, user_menu

NAME = "ViewRaw"
DESCRIPTION = "Copies the raw data of messages, people, servers and roles"
LABEL = "Copy Raw Data"
CATEGORY = "Developer"
HOW = "Right-click one of them, then oncord"
RESTART_NEEDED = False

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


def strip(node):
    if isinstance(node, dict):
        return {k: strip(v) for k, v in node.items() if k not in SENSITIVE}
    if isinstance(node, list):
        return [strip(v) for v in node]
    return node


def get(path):
    status, data = api("GET", path)
    if status != 200:
        return None, "Discord said {}.".format(status or "nothing")
    return data, None


def copied(data, problem):
    if problem:
        return problem
    text = json.dumps(strip(data), indent=4, sort_keys=True, ensure_ascii=False)
    return "Copied the raw data." if copy_text(text) else "Couldn't reach the clipboard."


def copy_role(gid, role_id):
    if not gid:
        return "oncord hasn't seen which server that role is in."
    data, problem = get(f"/guilds/{gid}/roles")
    role = next((r for r in data or [] if isinstance(r, dict) and r.get("id") == role_id), None)
    return copied(role, problem or (None if role else "No such role."))


message_menu(NAME, "copy", "Copy Raw Data", lambda cid, mid: copied(*fetch_message(cid, mid)), icon="Copy")
user_menu(NAME, "copy", "Copy Raw Data", lambda uid, gid: copied(*get(f"/users/{uid}/profile")))
server_menu(NAME, "copy", "Copy Raw Data", lambda gid: copied(*get(f"/guilds/{gid}")))
role_menu(NAME, "copy", "Copy Raw Data", copy_role)
