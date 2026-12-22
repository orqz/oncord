# SPDX-License-Identifier: GPL-3.0-or-later

import json

from oncord_api import MESSAGE_LINK, api, copy_text, fetch_message, message_menu, role_menu, server_menu, user_menu

NAME = "ViewRaw"
DESCRIPTION = "Copies the raw data of messages, people, servers and roles"
LABEL = "Copy Raw Data"
CATEGORY = "Developer"
ENABLED_BY_DEFAULT = False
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
LIMIT = 3800


def strip(node):
    if isinstance(node, dict):
        return {k: strip(v) for k, v in node.items() if k not in SENSITIVE}
    if isinstance(node, list):
        return [strip(v) for v in node]
    return node


def block(obj, lang="json"):
    text = json.dumps(strip(obj), indent=4, sort_keys=True, ensure_ascii=False) if lang == "json" else str(obj)
    if len(text) > LIMIT:
        text = text[:LIMIT] + "\n… (cut)"
    return "```{}\n{}\n```".format(lang, text.replace("```", "`\u200b``"))


def get(path):
    status, data = api("GET", path)
    if status != 200:
        return None, "Discord said {}.".format(status or "nothing")
    return data, None


def message(cid, mid):
    msg, problem = fetch_message(cid, mid)
    if problem:
        return problem
    out = block(msg)
    if msg.get("content"):
        out = "**Content**\n" + block(msg["content"], "md") + "\n**Message data**\n" + out
    return out


def on_command(args):
    a = args.split()
    m = MESSAGE_LINK.search(args)
    if m:
        return message(m.group(1), m.group(2))
    if not a:
        return None
    kind, ids = a[0].lower(), [x for x in a[1:] if x.isdigit()]
    if kind == "message" and len(ids) == 2:
        return message(*ids)
    paths = {"channel": "/channels/{}", "guild": "/guilds/{}", "server": "/guilds/{}", "user": "/users/{}/profile"}
    if kind in paths and len(ids) == 1:
        data, err = get(paths[kind].format(ids[0]))
        return err or block(data)
    if kind == "role" and len(ids) == 2:
        data, err = get(f"/guilds/{ids[0]}/roles")
        if err:
            return err
        role = next((r for r in data or [] if isinstance(r, dict) and r.get("id") == ids[1]), None)
        return block(role) if role else "No such role."
    return (
        "Use: viewraw <message link> · viewraw channel|guild|user <id> · "
        "viewraw message <channel id> <message id> · viewraw role <guild id> <role id>"
    )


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
