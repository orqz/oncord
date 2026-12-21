import json
import re

from oncord_api import api

NAME = "ViewRaw"
DESCRIPTION = "Copy and view the raw content/data of any message, channel or guild"
ENABLED_BY_DEFAULT = False

LINK = re.compile(r"https?://(?:\w+\.)?discord(?:app)?\.com/channels/(?:\d+|@me)/(\d+)/(\d+)")
SENSITIVE = ("email", "phone", "personal_connection_id", "fingerprint", "token", "mfa_enabled",
             "verified", "purchased_flags", "premium_usage_flags", "nsfw_allowed", "authenticator_types")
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
    data, err = get("/channels/{}/messages?limit=1&around={}".format(cid, mid))
    if err:
        return err
    msg = next((m for m in data or [] if isinstance(m, dict) and m.get("id") == mid), None)
    if not msg:
        return "Couldn't find that message."
    out = block(msg)
    if msg.get("content"):
        out = "**Content**\n" + block(msg["content"], "md") + "\n**Message data**\n" + out
    return out


def on_command(args):
    a = args.split()
    m = LINK.search(args)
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
        data, err = get("/guilds/{}/roles".format(ids[0]))
        if err:
            return err
        role = next((r for r in data or [] if isinstance(r, dict) and r.get("id") == ids[1]), None)
        return block(role) if role else "No such role."
    return ("Use: viewraw <message link> · viewraw channel|guild|user <id> · "
            "viewraw message <channel id> <message id> · viewraw role <guild id> <role id>")
