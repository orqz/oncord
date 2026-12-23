# SPDX-License-Identifier: GPL-3.0-or-later
"""oncord's own Discord requests: Phoenix's headers, rate limits, no automatic writes, nothing from plugins
that are off, and no made-up ids. No network: oncord_api._send is faked."""

import json
import os
import sys
import tempfile
import threading
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
os.environ["ONCORD_NO_NATIVE_BRIDGE"] = "1"
import oncord

oncord.CONFIG = Path(tempfile.mkdtemp()) / "settings.json"
from mitmproxy.test import tflow, tutils

import host
import oncord_api as A


def test_core_safety():
    class Clock:
        def __init__(self):
            self.t = 1000.0
            self.slept = []

        def __call__(self):
            return self.t

        def sleep(self, s):
            self.slept.append(round(s, 3))
            self.t += s

    calls = []
    answers = []  # (status, headers, body) to give, in order; default 200 {}

    def fake_send(method, url_path, data, headers, timeout):
        calls.append({"method": method, "path": url_path, "data": data, "headers": dict(headers)})
        if answers:
            status, hdrs, body = answers.pop(0)
            if status == "boom":
                raise OSError("network down")
            return status, hdrs, json.dumps(body).encode() if body is not None else b""
        return 200, {}, b"{}"

    A._send = fake_send

    def fresh():
        """A new limiter on a fake clock; nothing sent yet."""
        clock = Clock()
        A._limiter = A.Limiter(clock=clock, sleep=clock.sleep)
        calls.clear()
        answers.clear()
        A._log_once.clear()
        return clock

    def phoenix_request(path="/api/v9/users/@me", method="GET", **extra):
        f = tflow.tflow()
        f.request = tutils.treq(method=method.encode(), path=path.encode(), host="discord.com", port=443)
        f.request.headers.clear()
        for k, v in [
            ("host", "discord.com"),
            ("authorization", "TOKEN-1"),
            ("user-agent", "Discord-Phoenix/2.0 (Windows)"),
            ("x-super-properties", "eyJvcyI6IldpbmRvd3MifQ=="),
            ("x-discord-locale", "en-US"),
            ("x-discord-timezone", "Europe/Athens"),
            ("accept-language", "en-US"),
            ("accept-encoding", "gzip, br"),
            ("cookie", "__dcfduid=a"),
            ("cookie", "__sdcfduid=b"),
            ("content-type", "application/json"),
            ("content-length", "2"),
            ("x-context-properties", "eyJsb2NhdGlvbiI6IngifQ=="),
        ] + list(extra.items()):
            f.request.headers.add(k, v)
        f.request.content = b"{}"
        return f

    # headers, host, version
    A.API_HEADERS.clear()
    assert A.api("GET", "/users/@me") == (0, None) and not calls, "no login seen yet: nothing is sent"
    oncord.request(phoenix_request("/api/v10/channels/1/messages"))
    h = A.API_HEADERS
    assert h["authorization"] == "TOKEN-1" and h["user-agent"] == "Discord-Phoenix/2.0 (Windows)"
    assert h["x-super-properties"] == "eyJvcyI6IldpbmRvd3MifQ==" and h["x-discord-timezone"] == "Europe/Athens"
    assert h["x-discord-locale"] == "en-US" and h["accept-encoding"] == "gzip, br"
    assert h["cookie"] == "__dcfduid=a; __sdcfduid=b", h["cookie"]
    for per_request in ("content-type", "content-length", "x-context-properties", "host"):
        assert per_request not in h, per_request
    assert A.API_BASE == {"host": "discord.com", "path": "/api/v10"}

    fresh()
    with A.user_context():
        assert A.api("GET", "/users/@me")[0] == 200
        assert A.api("PATCH", "/users/@me/settings", {"a": 1})[0] == 200
    assert calls[0]["path"] == "/api/v10/users/@me" and calls[0]["headers"] == h and calls[0]["data"] is None
    assert calls[1]["headers"] == dict(h, **{"content-type": "application/json"}) and calls[1]["data"] == b'{"a":1}'
    assert A.api("GET", "//evil.example/x") == (0, None) and A.api("GET", "users") == (0, None)

    # a gzip answer is read like Phoenix would
    import gzip

    fresh()
    answers.append((200, {"content-encoding": "gzip"}, None))
    real_send = A._send
    A._send = lambda *a: (200, {"content-encoding": "gzip"}, gzip.compress(b'{"ok":true}'))
    with A.user_context():
        assert A.api("GET", "/users/@me") == (200, {"ok": True})
    A._send = real_send
    print("headers ok")

    # the limiter
    clock = fresh()
    with A.user_context():
        for i in range(A.BURST):
            A.api("GET", f"/channels/{100000000000000000 + i}")
        assert clock.slept == [], "a short burst goes at once"
        A.api("GET", "/channels/200000000000000000")
        assert clock.slept == [round(1 / A.RATE, 3)], clock.slept
        clock.t += 100
        clock.slept.clear()
        A.api("GET", "/channels/300000000000000000/messages?limit=1")
        A.api("GET", "/channels/300000000000000000/messages?limit=2")
        assert clock.slept == [A.ROUTE_GAP], "same route: ROUTE_GAP apart"
    assert A.route_of("GET", "/users/123456789012345678/profile") == "GET /users/:id/profile"
    assert (
        A.route_of("GET", "/channels/123456789012345678/messages/123456789012345679")
        == "GET /channels/123456789012345678/messages/:id"
    )
    print("limiter ok")

    # 429, X-RateLimit, errors: never retried
    clock = fresh()
    answers.append((429, {}, {"retry_after": 5, "global": False}))
    with A.user_context():
        assert A.api("GET", "/channels/400000000000000000")[0] == 429
        assert len(calls) == 1, "a 429 is never retried by api()"
        clock.slept.clear()
        A.api("GET", "/channels/400000000000000000")
        assert clock.slept and clock.slept[0] >= 5, clock.slept
        clock.t += 100
        clock.slept.clear()
        answers.append((429, {"x-ratelimit-scope": "global"}, {"retry_after": 8, "global": True}))
        A.api("GET", "/users/@me")
        A.api("GET", "/channels/500000000000000000")  # another route: the global block applies too
        assert clock.slept and clock.slept[0] >= 8, clock.slept
        clock.t += 100
        clock.slept.clear()
        answers.append((200, {"x-ratelimit-remaining": "0", "x-ratelimit-reset-after": "3.5"}, {}))
        A.api("GET", "/channels/600000000000000000")
        A.api("GET", "/channels/600000000000000000")
        assert clock.slept == [3.5], clock.slept
        clock.t += 100
        clock.slept.clear()
        answers.extend([("boom", None, None), (503, {}, None)])
        assert A.api("GET", "/channels/700000000000000000") == (0, None)
        A.api("GET", "/channels/700000000000000000")
        A.api("GET", "/channels/700000000000000000")
        assert clock.slept == [2.0, 4.0], "errors: a growing pause, " + str(clock.slept)
        # a wait longer than allowed: not sent, oncord's own 429
        answers.append((429, {}, {"retry_after": 600}))
        A.api("GET", "/channels/800000000000000000")
        n = len(calls)
        st, body = A.api("GET", "/channels/800000000000000000")
        assert st == 429 and body["oncord"] and body["retry_after"] > 500 and len(calls) == n
    print("429 / rate-limit headers / errors ok")

    # 401: stop until Phoenix logs in again
    fresh()
    answers.append((401, {}, {"message": "401: Unauthorized", "code": 0}))
    with A.user_context():
        assert A.api("GET", "/users/@me")[0] == 401
        assert A.api("GET", "/users/@me") == (0, None) and len(calls) == 1
        oncord.request(phoenix_request(authorization="TOKEN-2"))
        A.API_HEADERS["authorization"] = "TOKEN-2"
        A._limiter.auth_bad = "TOKEN-1"
        assert A.api("GET", "/users/@me")[0] == 200 and len(calls) == 2
    print("401 ok")

    # automatic requests
    clock = fresh()
    # no automatic writes: sends, edits, reactions, deletes, settings...
    for method, path in [
        ("POST", "/channels/1/messages"),
        ("PATCH", "/channels/1/messages/2"),
        ("PUT", "/channels/1/messages/2/reactions/x/@me"),
        ("DELETE", "/channels/1/messages/2"),
        ("POST", "/read-states/ack-bulk"),
        ("PATCH", "/users/@me/guilds/1/settings"),
        ("POST", "/users/@me/relationships"),
        ("PUT", "/guilds/1/members/@me"),
    ]:
        assert A.api(method, path, {}) == (0, None), (method, path)
    assert not calls
    assert A.api("POST", "/applications/123/external-assets", {"urls": ["https://x"]})[0] == 200, (
        "an asset lookup is a read"
    )
    with A.user_context():
        assert A.api("POST", "/channels/1/messages", {"content": "hi"})[0] == 200, "yours: sent"
    done = []
    t = threading.Thread(target=A.user_action(lambda: done.append(A.api("PATCH", "/channels/1/messages/2", {}))))
    t.start()
    t.join()
    assert done == [(200, {})], "a thread your command started still counts as yours"

    # cached and asked once
    clock = fresh()
    assert A.api("GET", "/channels/900000000000000000") == (200, {})
    assert A.api("GET", "/channels/900000000000000000") == (200, {}) and len(calls) == 1, "cached"
    clock.t += A.AUTO_CACHE + 1
    A.api("GET", "/channels/900000000000000000")
    assert len(calls) == 2, "asked again after AUTO_CACHE"

    # several threads asking for the same thing: one request
    fresh()
    gate = threading.Event()
    slow_calls = []

    def slow_send(*a):
        slow_calls.append(a)
        gate.wait(2)
        return 200, {}, b'{"id":"1"}'

    A._send = slow_send
    got = []
    ts = [threading.Thread(target=lambda: got.append(A.api("GET", "/users/111111111111111111"))) for _ in range(4)]
    for t in ts:
        t.start()
    time.sleep(0.2)
    gate.set()
    for t in ts:
        t.join()
    A._send = fake_send
    assert len(slow_calls) == 1 and got == [(200, {"id": "1"})] * 4, (len(slow_calls), got)

    # the cap: AUTO_PER_MINUTE automatic requests a minute, then oncord's own 429
    clock = fresh()
    for i in range(A.AUTO_PER_MINUTE):
        assert A.api("GET", f"/users/{200000000000000000 + i}")[0] == 200
        clock.t += 1.5
    st, body = A.api("GET", "/users/299999999999999999")
    assert st == 429 and body["oncord"] and len(calls) == A.AUTO_PER_MINUTE, (st, len(calls))
    with A.user_context():
        assert A.api("GET", "/users/299999999999999999")[0] == 200, "yours aren't capped"
    clock.t += 61
    assert A.api("GET", "/users/288888888888888888")[0] == 200, "a minute later: room again"
    print("automatic requests ok")

    # plugins that are off
    fresh()
    mod = types.ModuleType("oncord_plugin_fake")
    mod.NAME = "FakePlugin"
    exec("from oncord_api import api\ndef ask():\n    return api('GET', '/users/123456789012345678')", mod.__dict__)
    real_hook = A.hooks["plugin_enabled"]  # core/oncord.py's
    A.hooks["plugin_enabled"] = lambda name: name != "FakePlugin"
    assert mod.ask() == (0, None) and not calls, "an automatic request from a plugin that's off"
    with A.user_context():
        assert mod.ask()[0] == 200, "a command for it still works"
    A.hooks["plugin_enabled"] = lambda name: True
    assert mod.ask()[0] == 200
    A.hooks["plugin_enabled"] = real_hook
    # the real hook knows the real plugins
    oncord.CONFIG.write_text(json.dumps({"plugins": {"WhoReacted": True}}))
    assert real_hook("WhoReacted") and not real_hook("ValidUser")
    print("plugins that are off ok")

    # presence resends
    injected = []
    oncord.ctx = types.SimpleNamespace(
        master=types.SimpleNamespace(commands=types.SimpleNamespace(call=lambda *a: injected.append(a)))
    )
    oncord.LOOP = None
    flow = object()
    oncord.GATEWAYS.add(flow)
    REAL_PRESENCE_GAP = oncord.PRESENCE_GAP
    oncord.PRESENCE_GAP = 0.3
    oncord.CONFIG.write_text(json.dumps({"plugins": {}}))

    class Msg:
        def __init__(self, payload):
            self.content = json.dumps(payload).encode()

    p = {"status": "online", "since": 0, "afk": False, "activities": []}
    assert oncord.on_client_message(Msg({"op": 3, "d": p})) is None
    oncord.resend_presence()
    assert injected == [], "Discord already has exactly this presence: not sent again"
    oncord.LAST_PRESENCE["status"] = "dnd"
    oncord.resend_presence()
    oncord.resend_presence()
    assert injected == [], "within PRESENCE_GAP of Phoenix's own: waits"
    time.sleep(0.6)
    assert len(injected) == 1, injected
    assert injected[0][2] is False and json.loads(injected[0][3])["d"]["status"] == "dnd", "to Discord, once"
    oncord.resend_presence()
    time.sleep(0.4)
    assert len(injected) == 1, "the same presence again: nothing"
    oncord.GATEWAYS.discard(flow)
    oncord.PRESENCE_GAP = REAL_PRESENCE_GAP
    print("presence resends ok")

    # ids oncord made up never reach Discord
    assert oncord.on_client_message(Msg({"op": 13, "d": {"channel_id": host.OLD_CHAT_ID}})) is A.DROP
    assert oncord.on_client_message(Msg({"op": 13, "d": {"channel_id": "123"}})) is None

    def ack_bulk(states):
        f = tflow.tflow()
        f.request = tutils.treq(method=b"POST", path=b"/api/v9/read-states/ack-bulk", host="discord.com", port=443)
        f.request.headers["host"] = "discord.com"
        f.request.headers["content-type"] = "application/json"
        f.request.content = json.dumps({"read_states": states}).encode()
        oncord.request(f)
        return f

    f = ack_bulk([{"channel_id": host.OLD_CHAT_ID, "message_id": "5"}, {"channel_id": "77", "message_id": "6"}])
    assert f.response is None and json.loads(f.request.content)["read_states"] == [
        {"channel_id": "77", "message_id": "6"}
    ]
    f = ack_bulk([{"channel_id": host.OLD_CHAT_ID, "message_id": "5"}])
    assert f.response is not None and f.response.status_code == 204
    print("made-up ids ok")

    # third parties never get the Discord token
    import re

    leaks = []
    for path in sorted((ROOT / "plugins").glob("*/plugin.py")):
        src = path.read_text(encoding="utf-8")
        auth = [line for line in src.splitlines() if re.search(r"""["']authorization["']\s*:""", line, re.I)]
        # the one allowed: spotify_controls sends Spotify's own token (from Discord) to Spotify
        auth = [line for line in auth if '"Bearer " + bearer' not in line]
        if "API_HEADERS" in src or auth:
            leaks.append(path.parent.name)
    assert not leaks, "plugins that could send Discord's login elsewhere: " + ", ".join(leaks)
    print("no token to third parties ok")

    # no plugin calls Discord outside oncord_api
    DISCORD_API = re.compile(
        r"(?:discord(?:app)?\.com|discord\.gg)/api\b|\boncord_api\s*\.\s*API_BASE\b|import[^\n]*\bAPI_BASE\b"
    )
    OWN_CLIENT = re.compile(
        r"^\s*(?:import|from)\s+(?:http\.client|requests|httpx|aiohttp|socket|ssl|websocket|websockets|urllib3)\b", re.M
    )
    INTERNALS = re.compile(
        r"\boncord_api\s*\.\s*(?:_send|_conn|_limiter|Limiter|_refused)\b|"
        r"from\s+oncord_api\s+import[^\n]*\b(?:_send|_conn|_limiter|Limiter|_refused)\b"
    )
    # plugins allowed their own sockets, and why (never to Discord)
    LOCAL_SOCKETS = {"xs_overlay": 'HOST = "127.0.0.1"'}  # the XSOverlay app on this computer
    outside = []
    for path in sorted((ROOT / "plugins").glob("*/plugin.py")):
        src = path.read_text(encoding="utf-8")
        if path.parent.name in LOCAL_SOCKETS:
            assert LOCAL_SOCKETS[path.parent.name] in src, (
                path.parent.name + " talks to something other than this computer now"
            )
            src = OWN_CLIENT.sub("", src)
        for rx, what in (
            (DISCORD_API, "its own Discord API URL"),
            (OWN_CLIENT, "its own HTTP client"),
            (INTERNALS, "oncord_api internals"),
        ):
            if rx.search(src):
                outside.append(f"{path.parent.name}: {what}")
    # core: only oncord_api talks to Discord's API (oncord.py only proxies Phoenix's traffic)
    for path in sorted((ROOT / "core").glob("*.py")):
        if path.name != "oncord_api.py" and DISCORD_API.search(path.read_text(encoding="utf-8")):
            outside.append(f"core/{path.name}: its own Discord API URL")
    assert not outside, "calls Discord outside oncord_api.api(): " + "; ".join(outside)

    # the patterns do match
    assert DISCORD_API.search('urlopen("https://discord.com/api/v10" + p)') and not DISCORD_API.search(
        '"https://discord.com/channels/1/2"'
    )
    print("no plugin calls Discord outside oncord_api ok")

    # docs/discord-requests.md matches the code
    doc = (ROOT / "docs" / "discord-requests.md").read_text(encoding="utf-8")
    CALLS = re.compile(r"(?<![\w.])api\(|oncord_api\.api\(|guild_names\(|fetch_message\(")
    undocumented = []
    for path in sorted((ROOT / "plugins").glob("*/plugin.py")):
        src = path.read_text(encoding="utf-8")
        m = re.search(r"^NAME\s*=\s*[\"']([^\"']+)", src, re.M)
        if m and CALLS.search(src) and not re.search(r"\b" + re.escape(m.group(1)) + r"\b", doc, re.I):
            undocumented.append(m.group(1))
    assert not undocumented, "plugins calling Discord that docs/discord-requests.md doesn't list: " + ", ".join(
        undocumented
    )
    names = {
        re.search(r"^NAME\s*=\s*[\"']([^\"']+)", p.read_text(encoding="utf-8"), re.M).group(1).lower()
        for p in (ROOT / "plugins").glob("*/plugin.py")
        if re.search(r"^NAME\s*=", p.read_text(encoding="utf-8"), re.M)
    }
    listed = set()
    inventory = doc.split("## Inventory", 1)[1].split("### Core", 1)[0]  # the plugin tables
    for row in re.findall(r"^\| ([^|`]+?) (?:\(`[^)]*`\) )?\|", inventory, re.M):
        for n in row.split(","):
            n = n.strip()
            if n and n not in ("Rule", "Plugin", "What") and not set(n) <= set("- "):
                listed.add(n)
    gone = sorted(n for n in listed if n.lower() not in names)
    assert not gone, "docs/discord-requests.md lists plugins that don't exist: " + ", ".join(gone)
    for const, value in (
        ("BURST", A.BURST),
        ("RATE", A.RATE),
        ("ROUTE_GAP", A.ROUTE_GAP),
        ("AUTO_PER_MINUTE", A.AUTO_PER_MINUTE),
        ("AUTO_CACHE", A.AUTO_CACHE),
        ("PRESENCE_GAP", oncord.PRESENCE_GAP),
    ):
        shown = re.search(r"`" + const + r"` = ([\d.]+)", doc)
        assert shown and float(shown.group(1)) == float(value), (
            f"docs say {const} = {shown and shown.group(1)}, code {value}"
        )
    assert f"{int(A.MAX_WAIT[True])} s (automatic)" in doc and f"{int(A.MAX_WAIT[False])} s (yours)" in doc
    assert f"`AUTO_PER_MINUTE` = {A.AUTO_PER_MINUTE}" in doc and f"({A.AUTO_PER_MINUTE} automatic a minute)" in doc
    bs = (ROOT / "plugins" / "better_sessions" / "plugin.py").read_text(encoding="utf-8")
    mi = re.search(r"^MIN_INTERVAL = (\d+)", bs, re.M).group(1)
    assert f"at most every {mi} min" in doc and f"never under {mi}" in doc
    for plugin, const in (("valid_reply", "PER_MINUTE"),):
        v = re.search(
            r"^" + const + r" = (\d+)", (ROOT / "plugins" / plugin / "plugin.py").read_text(encoding="utf-8"), re.M
        ).group(1)
        row = next(
            line for line in doc.splitlines() if line.startswith("| " + {"valid_reply": "ValidReply"}[plugin] + " |")
        )
        assert f"{v} a minute" in row, (plugin, row)
    mle = re.search(
        r"^GAP = ([\d.]+)", (ROOT / "plugins" / "message_link_embeds" / "plugin.py").read_text(encoding="utf-8"), re.M
    ).group(1)
    assert f"{mle} s apart" in next(line for line in doc.splitlines() if line.startswith("| MessageLinkEmbeds |"))
    print("docs/discord-requests.md matches the code ok")
    print("ALL CORE SAFETY TESTS PASSED")


if __name__ == "__main__":
    test_core_safety()
