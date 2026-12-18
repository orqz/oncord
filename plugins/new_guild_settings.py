import re
import threading

from oncord_api import api, log_line

NAME = "NewGuildSettings"
DESCRIPTION = "Mute servers you join and turn off their @everyone/role pings"
ENABLED_BY_DEFAULT = False

INVITE = re.compile(r"^/invites/[^/]+$")
JOIN = re.compile(r"^/guilds/(\d+)/members/@me$")
QUIET = {"muted": True, "message_notifications": 1, "suppress_everyone": True,
         "suppress_roles": True, "mobile_push": False}


def quieten(guild_id):
    status, _ = api("PATCH", "/users/@me/guilds/{}/settings".format(guild_id), QUIET)
    log_line("NewGuildSettings: server {} -> {}".format(guild_id, status))


def joined(req, data):
    if req.method == "POST" and INVITE.match(req.oncord_path) and isinstance(data, dict):
        g = data.get("guild_id") or (data.get("guild") or {}).get("id")
        return g if data.get("new_member", True) else None
    m = JOIN.match(req.oncord_path)
    if req.method == "PUT" and m:
        return m.group(1)
    return None


def on_response(req, data):
    g = joined(req, data)
    if g:
        threading.Thread(target=quieten, args=(g,), daemon=True).start()
