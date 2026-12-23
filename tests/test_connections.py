# SPDX-License-Identifier: GPL-3.0-or-later
"""The plugin switches on Settings -> Connections, and what READY tells oncord. No network."""

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
os.environ["ONCORD_NO_NATIVE_BRIDGE"] = "1"  # no bridge thread, no live files
import oncord

for plugin in oncord.PLUGINS:  # on from the start here
    if plugin.NAME in ("PlatformIndicators", "QuickCSS", "SilentTyping"):
        plugin.ENABLED_BY_DEFAULT = True
from mitmproxy.test import tflow, tutils

import account
import connections_page
import gateway
import oncord_api

oncord.CONFIG = Path(tempfile.mkdtemp()) / "settings.json"
connections_page.hooks["native_page"] = lambda: False  # no Phoenix draws the native page
sent = []
connections_page.hooks["send_event"] = lambda e, d: sent.append((e, d))


def req(method, path, body=None):
    f = tflow.tflow()
    f.request = tutils.treq(
        method=method.encode(),
        path=path.encode(),
        host="discord.com",
        port=443,
        content=json.dumps(body).encode() if body is not None else b"",
    )
    f.request.headers["host"] = "discord.com"
    oncord.request(f)
    return f.response


# READY says who you are, and stays as Discord sent it
account.me["id"] = "0"
assert oncord_api.my_id() is None
ready = {
    "user": {"id": "42", "username": "orqz"},
    "users": [{"id": "7"}],
    "private_channels": [{"id": "9", "type": 1, "recipient_ids": ["7"]}],
}
before = json.dumps(ready)
assert not gateway._on_ready(ready) and json.dumps(ready) == before
assert oncord_api.my_id() == "42" and account.me["username"] == "orqz"
for odd in (None, [], {"user": None}):
    assert not gateway._on_ready(odd) and oncord_api.my_id() == "42"
print("ready ok")

# with the native page: never touched
connections_page.hooks["native_page"] = lambda: True
f = tflow.tflow(resp=True)
f.request = tutils.treq(method=b"GET", path=b"/api/v9/users/@me/connections", host="discord.com", port=443)
f.request.headers["host"] = "discord.com"
oncord.request(f)
real = [{"type": "spotify", "id": "s", "name": "me", "visibility": 1}]
f.response = tutils.tresp(content=json.dumps(real).encode())
oncord.response(f)
assert json.loads(f.response.content) == real, f.response.content
ready = {"user": {"id": "42"}, "connected_accounts": [dict(real[0])], "private_channels": []}
assert not gateway._on_ready(ready), "READY is as Discord sent it"
assert ready["connected_accounts"] == real, ready["connected_accounts"]
print("connections untouched with the page ok")
connections_page.hooks["native_page"] = lambda: False
# without the native page: one card per plugin, then the user's real connections, untouched
REAL = [
    {"type": "github", "id": "1", "name": "orqz", "visibility": 1},
    {"type": "domain", "id": "example.com", "name": "example.com", "visibility": 0},
    {"type": "spotify", "id": "s", "name": "me", "visibility": 1, "show_activity": True},
]
f = tflow.tflow(resp=True)
f.request = tutils.treq(method=b"GET", path=b"/api/v9/users/@me/connections", host="discord.com", port=443)
f.request.headers["host"] = "discord.com"
oncord.request(f)
f.response = tutils.tresp(content=json.dumps(REAL).encode())
oncord.response(f)
conns = json.loads(f.response.content)
n = len(oncord.PLUGINS)
assert len(conns) == n + len(REAL), conns
assert all(connections_page.is_ours(c) for c in conns[:n]), conns[:n]
assert conns[n:] == REAL, conns[n:]  # real ones: same entries, same order
afn = next(c for c in conns if c["name"].startswith("Anonymise File Names: "))
assert "🟢" not in afn["name"]
# asking again (Phoenix re-downloads after a switch) doesn't pile up cards
again = list(conns)
assert connections_page.on_connections_response(again) and len(again) == len(conns) and again[n:] == REAL
# READY's copy of the list: same rule
ready = {"user": {"id": "42"}, "connected_accounts": [dict(c) for c in REAL], "private_channels": []}
assert gateway._on_ready(ready)
assert ready["connected_accounts"][n:] == REAL and len(ready["connected_accounts"]) == n + len(REAL)
# with the native page there, nothing is added at all
connections_page.hooks["native_page"], saved = (lambda: True), connections_page.hooks["native_page"]
plain = [dict(c) for c in REAL]
assert connections_page.on_connections_response(plain) is False and plain == REAL
connections_page.hooks["native_page"] = saved
st = next(c for c in conns if c["id"] == "silenttyping.oncord")
assert st["visibility"] == 1 and st["id"] == "silenttyping.oncord"
r = req("PATCH", "/api/v9/users/@me/connections/domain/silenttyping.oncord", {"visibility": 0})
assert r.status_code == 200 and json.loads(r.content)["visibility"] == 0
assert json.loads(oncord.CONFIG.read_text(encoding="utf-8"))["plugins"]["SilentTyping"] is False
assert sent == [("USER_CONNECTIONS_UPDATE", {"user_id": "42"})], "Phoenix downloads the list again"
assert req("POST", "/api/v9/channels/5/typing") is None, "SilentTyping is off, typing must go to Discord"
req("PATCH", "/api/v9/users/@me/connections/domain/silenttyping.oncord", {"visibility": True})
assert json.loads(oncord.CONFIG.read_text(encoding="utf-8"))["plugins"]["SilentTyping"] is True
assert req("POST", "/api/v9/channels/5/typing").status_code == 204
assert req("PATCH", "/api/v9/users/@me/connections/github/1", {"visibility": 0}) is None, (
    "real connections go to Discord"
)
assert req("PATCH", "/api/v9/users/@me/connections/domain/example.com", {"visibility": 1}) is None
assert req("DELETE", "/api/v9/users/@me/connections/spotify/s") is None
print("connections ok")
print("ALL CONNECTIONS TESTS PASSED")
