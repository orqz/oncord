# SPDX-License-Identifier: GPL-3.0-or-later

import re
import threading

from oncord_api import api, define_settings, json_body, log_line, my_id, user_action

NAME = "NewGuildSettings"
DESCRIPTION = "Sets the notifications of every server you join the way you like"
LABEL = "New Server Settings"
CATEGORY = "Servers & Members"
ENABLED_BY_DEFAULT = False

SETTINGS = define_settings(
    NAME,
    {
        "guild": {"type": "bool", "label": "Mute server", "description": "Mutes the server", "default": True},
        "messages": {
            "type": "select",
            "label": "Messages",
            "description": "Which messages notify you",
            "default": 3,
            "options": [(0, "All messages"), (1, "Only @mentions"), (2, "Nothing"), (3, "Server default")],
        },
        "everyone": {
            "type": "bool",
            "label": "Mute @everyone",
            "description": "Silences pings to @everyone and @here",
            "default": True,
        },
        "role": {"type": "bool", "label": "Mute roles", "description": "Silences pings to your roles", "default": True},
        "highlights": {
            "type": "bool",
            "label": "Mute highlights",
            "description": "Turns highlights off",
            "default": True,
        },
        "events": {"type": "bool", "label": "Mute events", "description": "Silences new events", "default": True},
        "showAllChannels": {
            "type": "bool",
            "label": "All channels visible",
            "description": "Show every channel, not only the ones you pick",
            "default": True,
            "hidden": True,
        },
    },
)

INVITE = re.compile(r"^/invites/[^/]+$")
JOIN = re.compile(r"^/guilds/(\d+)/members/@me$")
SERVER_DEFAULT = 3
# Discord's field for each setting -> our setting
FIELDS = {
    "muted": "guild",
    "suppress_everyone": "everyone",
    "suppress_roles": "role",
    "mute_scheduled_events": "events",
}


def settings_body():
    s = SETTINGS.store
    body = {field: bool(getattr(s, key)) for field, key in FIELDS.items()}
    body["notify_highlights"] = int(s.highlights)  # not a bool: 0 default, 1 off, 2 on
    if s.messages != SERVER_DEFAULT:
        body["message_notifications"] = s.messages
    return body


def apply(guild_id):
    if not str(guild_id).isdigit():
        return None
    status, _ = api("PATCH", f"/users/@me/guilds/{guild_id}/settings", settings_body())
    log_line(f"NewGuildSettings: server {guild_id} -> {status}")
    return status


def apply_later(guild_id):
    threading.Thread(target=user_action(apply), args=(guild_id,), daemon=True).start()


def lurking(req):
    if str(req.query.get("lurker", "")).lower() in ("true", "1"):
        return True
    body = json_body(req)
    return isinstance(body, dict) and bool(body.get("lurker"))


def joined(req, data):
    if req.method == "POST" and INVITE.match(req.oncord_path) and isinstance(data, dict):
        g = data.get("guild_id") or (data.get("guild") or {}).get("id")
        return g if data.get("new_member", True) else None
    m = JOIN.match(req.oncord_path)
    if req.method == "PUT" and m and not lurking(req):
        return m.group(1)
    return None


def on_response(req, data):
    g = joined(req, data)
    if g:
        apply_later(g)


def on_dispatch(event, data):
    if event != "GUILD_JOIN_REQUEST_UPDATE" or not isinstance(data, dict):
        return None
    request = data.get("request") or {}
    if data.get("status") == "APPROVED" and str(request.get("user_id")) == str(my_id()):
        apply_later(data.get("guild_id") or request.get("guild_id"))
    return None


def on_command(args):
    parts = args.split()
    if not parts or parts[0].lower() != "apply":
        return None
    if len(parts) != 2 or not parts[1].isdigit():
        return "Usage: newguildsettings apply <guild id>"
    status = apply(parts[1])
    if status and 200 <= status < 300:
        return f"Server {parts[1]} now has your notification settings."
    return f"Discord said no ({status}) for server {parts[1]}."
