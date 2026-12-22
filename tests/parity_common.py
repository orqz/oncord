# SPDX-License-Identifier: GPL-3.0-or-later

import importlib.util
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
import plugin_files
import plugin_loader

P = {p.NAME: p for p in oncord.PLUGINS}
ME = "42"
account.me["id"] = ME
sent = []  # events pushed to Phoenix: (event, data)
notes = []  # what notify() was told to show
oncord_api.hooks["send_event"] = lambda e, d: sent.append((e, d))
oncord_api.hooks["connected"] = lambda: True
oncord_api.hooks["notify"] = notes.append


def load_waiting(name):
    for folder, path in plugin_files.find_plugins(ROOT / "plugins")[0]:
        if f'NAME = "{name}"' not in path.read_text(encoding="utf-8"):
            continue
        spec = importlib.util.spec_from_file_location(f"oncord_plugin_{folder}", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        assert mod.NAME == name and mod.WAITING is True and name not in P
        sys.modules[spec.name] = P[name] = mod
        plugin_loader.PLUGINS.append(mod)
        return mod
    raise AssertionError(f"no plugin called {name}")


def menu(kind, plugin, action, *ids):
    """Click a plugin's entry in a right-click menu and wait. Returns what it told you, or None."""
    n = len(notes)
    a, b = (*ids, "0")[:2]
    assert menus.menu_click(kind, plugin, action, a, b, wait=True), (kind, plugin, action)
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


def dispatch(event, data):
    oncord_guilds.on_dispatch(event, data)
    for p in oncord.active_plugins():
        if oncord._call(p, "on_dispatch", event, data) is oncord_api.DROP:
            return oncord_api.DROP
    return data
