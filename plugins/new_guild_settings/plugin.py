# SPDX-License-Identifier: GPL-3.0-or-later
"""Sends your notification settings for a server right after you join it here: POST /invites/<code>, or PUT
/guilds/<id>/members/@me from discovery unless that is a lurker preview."""

import re
import threading

import oncord_guilds
from oncord_api import Ask, api, ask_menu, define_settings, json_body, log_line, notify, user_action

NAME = "NewGuildSettings"
DESCRIPTION = "Mutes every server you join, which is saved on your account"
LABEL = "New Server Settings"
CATEGORY = "Servers & Members"
HOW = "Join a server, or right-click one you're in"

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
            "label": "See every channel",
            "description": "Shows every channel of a community you join, not only the ones picked for you",
            "default": True,
        },
    },
)

INVITE = re.compile(r"^/invites/[^/]+$")
JOIN = re.compile(r"^/guilds/(\d+)/members/@me$")
SERVER_DEFAULT = 3
SHOW_ALL = 1 << 13  # "Show All Channels". The other flags of a server just joined are off
# Discord's field -> our setting
FIELDS = {
    "muted": "guild",
    "suppress_everyone": "everyone",
    "suppress_roles": "role",
    "mute_scheduled_events": "events",
}


def settings_body(joined=None):
    """A server you were in before may have other flags, which this would switch off."""
    s = SETTINGS.store
    body = {field: bool(getattr(s, key)) for field, key in FIELDS.items()}
    body["notify_highlights"] = int(s.highlights)  # 0 default, 1 off, 2 on
    if s.messages != SERVER_DEFAULT:
        body["message_notifications"] = s.messages
    if s.showAllChannels and "COMMUNITY" in ((joined or {}).get("features") or []):
        body["flags"] = SHOW_ALL
    return body


def apply(guild_id, name=None, joined=None):
    """Returns what went wrong, for the menu."""
    if not str(guild_id).isdigit():
        return None
    status, _ = api("PATCH", f"/users/@me/guilds/{guild_id}/settings", settings_body(joined))
    log_line(f"NewGuildSettings: sent, Discord said {status}")
    if 200 <= status < 300:
        name = name or oncord_guilds.guild_name(guild_id) or "the new server"
        done = f"Muted {name}" if SETTINGS.store.guild else f"Changed the notifications of {name}"
        notify(f"{done}. This is saved on your account; you can change it in the server's notification settings.")
        return None
    return f"Couldn't change it, Discord said {status or 'nothing'}."


def describe():
    s = SETTINGS.store
    muted = [
        text for key, text in (("everyone", "@everyone"), ("role", "roles"), ("events", "events")) if getattr(s, key)
    ]
    parts = ["mute it" if s.guild else "unmute it"]
    if s.messages != SERVER_DEFAULT:
        parts.append(
            {0: "notify for all messages", 1: "notify for @mentions only", 2: "notify for nothing"}[s.messages]
        )
    if muted:
        parts.append("silence " + ", ".join(muted))
    return ", ".join(parts)


def ask_apply(gid):
    name = oncord_guilds.guild_name(gid, ask=True) or "this server"
    return Ask(
        f"Use your New Server Settings for {name[:60]}: {describe()}? Its own notification settings are replaced.",
        f"Yes, Change {name}",
        lambda: apply(gid, name),
    )


def apply_later(guild_id, joined):
    # clicking Join is your action, so api() lets the PATCH through
    threading.Thread(target=user_action(apply), args=(guild_id, joined.get("name"), joined), daemon=True).start()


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
        guild = data.get("guild") if isinstance(data, dict) else None
        if not isinstance(guild, dict):  # discovery answers with the server itself
            guild = {"features": data.get("features")} if isinstance(data, dict) else {}
        apply_later(g, guild)


ask_menu("server", NAME, "apply", "Apply New Server Settings", ask_apply, top=True)
