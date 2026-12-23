# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared setup for plugins/*/test.py: oncord with its plugins, fed fake traffic. No network, settings in a
temp file.

    from parity_common import P, ME, sent, notes, turn_on, set_setting, send, answer, dispatch, menu
"""

import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
os.environ["ONCORD_NO_NATIVE_BRIDGE"] = "1"
os.environ.setdefault("ONCORD_DATA_DIR", tempfile.mkdtemp(prefix="oncord-test-"))  # oncord.log: never your real one
os.environ.setdefault("XDG_CONFIG_HOME", tempfile.mkdtemp(prefix="oncord-test-"))  # native-*.txt: never your real ones
import oncord

oncord.CONFIG = Path(tempfile.mkdtemp()) / "settings.json"
from mitmproxy.test import tflow, tutils

import account
import menus
import oncord_api
import oncord_guilds
import open_channel
import plugin_loader

P = {p.NAME: p for p in oncord.PLUGINS}
ME = "42"
account.me["id"] = ME
sent = []  # events pushed to Phoenix: (event, data)
notes = []  # what notify() was told to show
oncord_api.hooks["send_event"] = lambda e, d: sent.append((e, d))
oncord_api.hooks["connected"] = lambda: True
oncord_api.hooks["notify"] = notes.append


def menu(kind, plugin, action, *ids, target=""):
    """Click a plugin's entry in a right-click menu and wait. Returns what it told you, or None. target: the picture,
    emoji or marked text it was opened on."""
    n = len(notes)
    a, b = (*ids, "0")[:2]
    assert menus.menu_click(kind, plugin, action, a, b, wait=True, target=target), (kind, plugin, action)
    return notes[n] if len(notes) > n else None


def shows(kind, plugin, action, item):
    """Is this entry shown for this message, person, server or role id?"""
    when = menus._menu[(kind, plugin, action)]["when"]
    return when is None or bool(when(item))


def _touch():
    t = time.time_ns() + 10**9
    os.utime(oncord.CONFIG, ns=(t, t))


def turn_on(*names):
    """Only these plugins on; plugin settings are reset to their defaults."""
    oncord.CONFIG.write_text(json.dumps({"plugins": dict.fromkeys(names, True)}))
    _touch()


def set_setting(plugin, key, value):
    """As the settings page does it."""
    P[plugin].SETTINGS.set(key, value)
    _touch()


def send(method, path, body=None):
    """Run a request through the whole proxy; returns (flow, body Discord would get)."""
    f = tflow.tflow()
    f.request = tutils.treq(method=method.encode(), path=path.encode(), host="discord.com", port=443)
    f.request.headers["host"] = "discord.com"
    f.request.content = b""
    if body is not None:
        f.request.headers["content-type"] = "application/json"
        f.request.content = json.dumps(body).encode()
    oncord.request(f)
    out = json.loads(f.request.content) if f.request.content else None
    return f, out


def answer(path, data, method="GET"):
    """Run a Discord answer through the proxy's response hook; returns what Phoenix gets."""
    f = tflow.tflow(resp=True)
    f.request = tutils.treq(method=method.encode(), path=path.encode(), host="discord.com", port=443)
    f.request.headers["host"] = "discord.com"
    oncord.request(f)
    f.response = tutils.tresp(status_code=200, content=json.dumps(data).encode())
    f.response.headers["content-type"] = "application/json"
    oncord.response(f)
    return json.loads(f.response.content)


def go_to(cid):
    """Open a channel in Phoenix: it asks for the history."""
    send("GET", f"/api/v9/channels/{cid}/messages?limit=50")


def dispatch(event, data):
    """Run a gateway event through the shared server view and every active plugin. Returns oncord_api.DROP
    if one dropped it, else the (edited) data."""
    oncord_guilds.on_dispatch(event, data)
    open_channel.on_dispatch(event, data)
    for p in plugin_loader.active().with_hook("on_dispatch"):
        if oncord._call(p, "on_dispatch", event, data) is oncord_api.DROP:
            return oncord_api.DROP
    return data
