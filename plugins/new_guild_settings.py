import re
import threading

from oncord_api import api, define_settings, json_body, log_line, my_id

NAME = "NewGuildSettings"
DESCRIPTION = "Automatically mute new servers and change various other settings upon joining"
ENABLED_BY_DEFAULT = False

SETTINGS = define_settings(NAME, {
    "guild": {"type": "bool", "label": "Mute guild", "description": "Mute Guild automatically",
              "default": True},
    "messages": {"type": "select", "label": "Messages", "description": "Server Notification Settings",
                 "default": 3, "options": [(0, "All messages"), (1, "Only @mentions"), (2, "Nothing"),
                                           (3, "Server default")]},
    "everyone": {"type": "bool", "label": "Suppress everyone", "description": "Suppress @everyone and @here",
                 "default": True},
    "role": {"type": "bool", "label": "Suppress roles", "description": "Suppress All Role @mentions",
             "default": True},
    "highlights": {"type": "bool", "label": "Suppress highlights",
                   "description": "Suppress Highlights automatically", "default": True},
    "events": {"type": "bool", "label": "Mute events", "description": "Mute New Events automatically",
               "default": True},
    "showAllChannels": {"type": "bool", "label": "Show all channels",
                        "description": "Show all channels automatically", "default": True},
})

INVITE = re.compile(r"^/invites/[^/]+$")
JOIN = re.compile(r"^/guilds/(\d+)/members/@me$")


def settings_body():
    s = SETTINGS.store
    return {"muted": s.guild, "suppress_everyone": s.everyone, "suppress_roles": s.role,
            "mute_scheduled_events": s.events, "notify_highlights": 1 if s.highlights else 0}


def apply(guild_id):
    if guild_id in (None, "", "@me", "null"):
        return []
    path = "/users/@me/guilds/{}/settings".format(guild_id)
    statuses = [api("PATCH", path, settings_body())[0]]
    if SETTINGS.store.messages != 3:
        statuses.append(api("PATCH", path, {"message_notifications": SETTINGS.store.messages})[0])
    log_line("NewGuildSettings: server {} -> {}".format(guild_id, statuses))
    return statuses


def apply_later(guild_id):
    threading.Thread(target=apply, args=(guild_id,), daemon=True).start()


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
    statuses = apply(parts[1])
    if all(s and 200 <= s < 300 for s in statuses):
        return "Applied NewGuildSettings to server {}.".format(parts[1])
    return "Discord said no ({}) for server {}.".format(", ".join(str(s) for s in statuses), parts[1])
