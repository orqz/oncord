# SPDX-License-Identifier: GPL-3.0-or-later
"""Settings -> Connections as a list of plugin switches: the fallback when the native oncord page isn't
loaded.

Each plugin becomes a fake card; its "Display on profile" switch sends PATCH /users/@me/connections/<type>/<id>.
Requests for fake cards are answered here and never reach Discord. Real connections are left alone.
"""

import json
import re

from mitmproxy import http

from account import me

# set by wire() in core/oncord.py
hooks = {
    "plugins": list,  # -> [(name, description, on)]
    "label": lambda name: name,  # -> the plugin's display name
    "off": lambda name: False,  # -> True if its native part doesn't fit this Phoenix
    "native_page": lambda: False,  # -> True while Phoenix draws the native oncord page
    "set_plugin": lambda name, on: None,
    "flipped": lambda name: None,  # a plugin was switched here: it may need a restart prompt
    "send_event": lambda event, data: None,
}

CONN_TYPE = "domain"  # domain connections have no brand logo
CONN_SUFFIX = ".oncord"
OFF = "Off with this Discord version, until an oncord update"


def connection_id(name):
    return name.lower() + CONN_SUFFIX


def is_ours(conn):
    """No real domain ends in .oncord."""
    return isinstance(conn, dict) and conn.get("type") == CONN_TYPE and str(conn.get("id", "")).endswith(CONN_SUFFIX)


def fake_connections():
    return [
        {
            "type": CONN_TYPE,
            "id": connection_id(name),
            # the card shows nothing but the name, so the description goes here too
            "name": f"{hooks['label'](name)}: {OFF if hooks['off'](name) else desc}",
            "visibility": 1 if on else 0,
            "friend_sync": False,
            "show_activity": False,
            "verified": True,
            "revoked": False,
            "two_way_link": False,
            "metadata_visibility": 0,
            "integrations": [],
        }
        for name, desc, on in hooks["plugins"]()
    ]


def on_connections_response(conns):
    """Put the plugin cards at the top of a connections list, in place. True if it changed."""
    if not isinstance(conns, list) or hooks["native_page"]():
        return False
    conns[:] = fake_connections() + [c for c in conns if not is_ours(c)]
    return True


CONN_RE = re.compile(r"^/users/@me/connections/([^/]+)/([^/]+)$")


def on_connection_request(req):
    m = CONN_RE.match(req.oncord_path)
    if not m or not m.group(2).endswith(CONN_SUFFIX):
        return None
    names = {connection_id(n): n for n, _d, _on in hooks["plugins"]()}
    name = names.get(m.group(2))
    if name is None:
        return http.Response.make(404, b"")
    if req.method == "PATCH":
        try:
            body = req.json()
        except (TypeError, ValueError):
            body = {}
        if "visibility" in body:
            hooks["set_plugin"](name, bool(body["visibility"]))
            hooks["flipped"](name)
    if req.method == "DELETE":  # "Disconnect" turns the plugin off
        hooks["set_plugin"](name, False)
        hooks["flipped"](name)
    # makes Phoenix download the list again, so the cards show their new state
    if req.method in ("PATCH", "DELETE"):
        hooks["send_event"]("USER_CONNECTIONS_UPDATE", {"user_id": me.get("id")})
    if req.method == "DELETE":
        return http.Response.make(204, b"")
    conn = next(c for c in fake_connections() if c["id"] == m.group(2))
    return http.Response.make(200, json.dumps(conn).encode(), {"content-type": "application/json"})
